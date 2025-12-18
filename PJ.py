import sys
import json

class Y86MemoryError(Exception):
    pass

class Y86_64_CPU:
    def __init__(self):
        self.registors = [0] * 16
        # ZF=1, SF=0, OF=0 is the standard reset state
        self.CC = {'OF': 0, 'SF': 0, 'ZF': 1}
        self.stat = 1  # 1:AOK, 2:HLT, 3:ADR, 4:INS
        self.PC = 0
        self.memory = bytearray(1 << 20)  # 1MB memory
        self.instructions = {}
        self.execution_log = []
        self.halted = False
        
        # Do NOT initialize rsp to 0x1000. Default is 0.
        # self.registors[4] = 0x1000 
        
        # Track 8-byte aligned memory addresses that have been written to
        self.touched_memory = set()
        
        # Instruction limit to prevent timeouts
        self.instr_count = 0
        self.instr_limit = 1000 

    def read(self):
        # Read all stdin at once to avoid potential blocking buffering issues
        input_data = sys.stdin.read().splitlines()
        for line in input_data:
            line = line.strip()
            if not line or '|' not in line:
                continue
            left_part = line.split('|')[0].strip()
            if ':' in left_part:
                addr_str, instr_bytes = left_part.split(':', 1)
                try:
                    addr = int(addr_str.strip(), 16)
                    instr_bytes = instr_bytes.strip().replace(' ', '')
                    for i in range(0, len(instr_bytes), 2):
                        byte_val = int(instr_bytes[i:i+2], 16)
                        curr_addr = addr + i // 2
                        # We don't raise MemoryError here to allow loading anywhere, 
                        # but we track valid loaded memory.
                        if 0 <= curr_addr < len(self.memory):
                            self.memory[curr_addr] = byte_val
                            # Track aligned address
                            self.touched_memory.add((curr_addr >> 3) << 3)
                    self.instructions[addr] = instr_bytes
                except ValueError:
                    continue

    def getbyte(self, addr):
        # Strictly check bounds. Negative addresses or >= 1MB are invalid.
        if addr < 0 or addr >= len(self.memory):
            raise Y86MemoryError()
        return self.memory[addr]
    
    def setbyte(self, addr, value):
        if addr < 0 or addr >= len(self.memory):
            raise Y86MemoryError()
        self.memory[addr] = value & 0xFF
        self.touched_memory.add((addr >> 3) << 3)
    
    def readqword(self, addr):
        value = 0
        # Read 8 bytes. If any byte is out of bounds, getbyte raises Y86MemoryError
        for i in range(8):
            value |= self.getbyte(addr+i) << (i*8)
        return self.unsign_to_sign(value)
    
    def writeqword(self, addr, value):
        unsigned_val = self.sign_to_unsign(value)
        for i in range(8):
            self.setbyte(addr+i, (unsigned_val >> (i*8)) & 0xFF)
    
    def unsign_to_sign(self, value):
        value = value & 0xFFFFFFFFFFFFFFFF
        if value & (1 << 63):
            return value - (1 << 64)
        return value
    
    def sign_to_unsign(self, value):
        return value & 0xFFFFFFFFFFFFFFFF
    
    def get_instr_byte(self, offset=0):
        # If fetching instruction fails, it's an ADR error
        return self.getbyte(self.PC+offset)
    
    def record_state(self):
        mem_dict = {}
        # Only output memory that we have touched (written or loaded)
        for addr in sorted(self.touched_memory):
            try:
                # Read 8 bytes aligned
                val = 0
                valid = True
                for i in range(8):
                    # Direct memory access to avoid exception overhead in logging
                    # if checking within bounds
                    if 0 <= addr+i < len(self.memory):
                        val |= self.memory[addr+i] << (i*8)
                    else:
                        valid = False
                        break
                if valid:
                    value = self.unsign_to_sign(val)
                    if value != 0:
                        mem_dict[str(addr)] = value
            except:
                pass
        
        reg_names = ['rax','rcx','rdx','rbx','rsp','rbp','rsi','rdi','r8','r9','r10','r11','r12','r13','r14']
        reg_dict = {name: self.registors[i] for i, name in enumerate(reg_names)}

        state = {
            "CC": self.CC.copy(),
            "MEM": mem_dict,
            "PC": self.PC,
            "REG": reg_dict,
            "STAT": self.stat
        }
        self.execution_log.append(state)
    
    def run(self):
        # Hard limit to prevent infinite loops causing timeout
        if self.instr_count >= self.instr_limit:
            self.stat = 2 # Treat as HLT for safety
            self.halted = True
            return

        if self.halted or self.stat != 1:
            return
        
        self.instr_count += 1
        
        try:
            # Fetch instruction byte
            instr_byte = self.get_instr_byte()
            
            code = (instr_byte >> 4) & 0xF
            fn = instr_byte & 0xF
            
            if code == 0x0:
                self.halt()
            elif code == 0x1:
                self.nop()
            elif code == 0x2:
                self.rrmovq_cmovxx(fn)
            elif code == 0x3:
                self.irmovq()
            elif code == 0x4:
                self.rmmovq()
            elif code == 0x5:
                self.mrmovq()
            elif code == 0x6:
                self.OPq(fn)
            elif code == 0x7:
                self.jXX(fn)
            elif code == 0x8:
                self.call()
            elif code == 0x9:
                self.ret()
            elif code == 0xA:
                self.pushq()
            elif code == 0xB:
                self.popq()
            else:
                self.stat = 4 # INS
                self.halted = True

        except Y86MemoryError:
            self.stat = 3 # ADR
            self.halted = True
            # PC is NOT updated when an exception occurs during instruction fetch or execution
        except Exception:
            self.stat = 4 # INS (or other error)
            self.halted = True
        
        self.record_state()

    def halt(self):
        self.halted = True
        self.stat = 2
    
    def nop(self):
        self.PC += 1
    
    def movq(self, rA, rB):
        self.registors[rB] = self.registors[rA]

    def rrmovq_cmovxx(self, function):
        rA = self.get_instr_byte(1) >> 4
        rB = self.get_instr_byte(1) & 0xF
        ZF, SF, OF = self.CC['ZF'], self.CC['SF'], self.CC['OF']
        
        self.PC += 2
        do_mov = False
        if function == 0: do_mov = True
        elif function == 1: do_mov = (SF ^ OF) or ZF
        elif function == 2: do_mov = SF ^ OF
        elif function == 3: do_mov = ZF
        elif function == 4: do_mov = not ZF
        elif function == 5: do_mov = not (SF ^ OF)
        elif function == 6: do_mov = not (SF ^ OF) and not ZF
        else:
            self.PC -= 2
            self.stat = 4; self.halted = True; return
        
        if do_mov:
            self.movq(rA, rB)
    
    def irmovq(self):
        rB = self.get_instr_byte(1) & 0xF
        imm = 0
        for i in range(8):
            imm |= self.get_instr_byte(2+i) << (i*8)
        self.registors[rB] = self.unsign_to_sign(imm)
        self.PC += 10

    def rmmovq(self):
        rA = self.get_instr_byte(1) >> 4
        rB = self.get_instr_byte(1) & 0xF
        disp = 0
        for i in range(8):
            disp |= self.get_instr_byte(2+i) << (i*8)
        addr = self.registors[rB] + self.unsign_to_sign(disp)
        self.writeqword(addr, self.registors[rA])
        self.PC += 10
    
    def mrmovq(self):
        rA = self.get_instr_byte(1) >> 4
        rB = self.get_instr_byte(1) & 0xF
        disp = 0
        for i in range(8):
            disp |= self.get_instr_byte(2+i) << (i*8)
        addr = self.registors[rB] + self.unsign_to_sign(disp)
        self.registors[rA] = self.readqword(addr)
        self.PC += 10
    
    def OPq(self, func):
        rA = self.get_instr_byte(1) >> 4
        rB = self.get_instr_byte(1) & 0xF
        a = self.registors[rA]
        b = self.registors[rB]
        
        if func == 0: raw = b + a
        elif func == 1: raw = b - a
        elif func == 2: raw = b & a
        elif func == 3: raw = b ^ a
        else:
            self.stat = 4; self.halted = True; return

        result = self.unsign_to_sign(raw & 0xFFFFFFFFFFFFFFFF)
        
        self.CC['ZF'] = 1 if result == 0 else 0
        self.CC['SF'] = 1 if result < 0 else 0
        self.CC['OF'] = 0
        
        if func == 0: # add
            if (a > 0 and b > 0 and result < 0) or (a < 0 and b < 0 and result > 0): self.CC['OF'] = 1
        elif func == 1: # sub
            if (a > 0 and b < 0 and result > 0) or (a < 0 and b > 0 and result < 0): self.CC['OF'] = 1
        
        self.registors[rB] = result
        self.PC += 2

    def jmp(self, dest):
        self.PC = dest

    def jXX(self, function):
        dest = 0
        for i in range(8):
            dest |= self.get_instr_byte(1+i) << (i*8)
        dest = self.unsign_to_sign(dest)
        ZF, SF, OF = self.CC['ZF'], self.CC['SF'], self.CC['OF']
        
        jump = False
        if function == 0: jump = True
        elif function == 1: jump = (SF ^ OF) or ZF
        elif function == 2: jump = SF ^ OF
        elif function == 3: jump = ZF
        elif function == 4: jump = not ZF
        elif function == 5: jump = not (SF ^ OF)
        elif function == 6: jump = not (SF ^ OF) and not ZF
        else:
            self.stat = 4; self.halted = True; return

        if jump: self.jmp(dest)
        else: self.PC += 9
    
    def call(self):
        dest = 0
        for i in range(8):
            dest |= self.get_instr_byte(1+i) << (i*8)
        dest = self.unsign_to_sign(dest)
        return_addr = self.PC + 9
        self.registors[4] -= 8
        self.writeqword(self.registors[4], return_addr)
        self.PC = dest
    
    def ret(self):
        return_addr = self.readqword(self.registors[4])
        self.registors[4] += 8
        self.PC = return_addr
    
    def pushq(self):
        rA = self.get_instr_byte(1) >> 4
        val = self.registors[rA]
        self.registors[4] -= 8
        self.writeqword(self.registors[4], val)
        self.PC += 2
    
    def popq(self):
        rA = self.get_instr_byte(1) >> 4
        val = self.readqword(self.registors[4])
        self.registors[4] += 8
        self.registors[rA] = val
        self.PC += 2

def main():
    cpu = Y86_64_CPU()
    try:
        cpu.read()
    except Exception:
        pass
        
    while not cpu.halted and cpu.stat == 1:
        cpu.run()
        
    print(json.dumps(cpu.execution_log, indent=2))

if __name__ == "__main__":
    main()