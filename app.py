import streamlit as st
import pandas as pd
import os
import streamlit.components.v1 as components
from PJ import Y86_64_CPU

# ==========================================
# 1. 核心逻辑
# ==========================================
class WebY86CPU(Y86_64_CPU):
    def __init__(self, code_content):
        super().__init__()
        self.code_content = code_content

    def read(self):
        input_data = self.code_content.splitlines()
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
                        if 0 <= curr_addr < len(self.memory):
                            self.memory[curr_addr] = byte_val
                            self.touched_memory.add((curr_addr >> 3) << 3)
                    self.instructions[addr] = instr_bytes
                except ValueError:
                    continue

def format_hex(val):
    try:
        return f"0x{int(val):X}"
    except:
        return str(val)

def load_test_files(directory="test"):
    if not os.path.exists(directory):
        return []
    files = [f for f in os.listdir(directory) if f.endswith(".yo")]
    return sorted(files)

def run_simulation(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    cpu = WebY86CPU(content)
    try:
        cpu.read()
    except Exception:
        pass 
    
    cpu.record_state()
    
    while not cpu.halted and cpu.stat == 1:
        cpu.run()
    
    lines = content.splitlines()
    pc_map = {}
    for idx, line in enumerate(lines):
        part = line.split('|')[0].strip()
        if ':' in part:
            try:
                addr = int(part.split(':')[0].strip(), 16)
                pc_map[addr] = idx
            except: pass
            
    return cpu.execution_log, lines, pc_map

# ==========================================
# 2. 页面设置与 CSS
# ==========================================
st.set_page_config(page_title="Y86-64 Simulator", layout="wide")

st.markdown("""
<style>
    /* 寄存器卡片 */
    .reg-card {
        background-color: var(--secondary-background-color);
        border: 1px solid rgba(128, 128, 128, 0.2);
        border-radius: 6px;
        padding: 6px;
        margin-bottom: 8px;
        text-align: center;
            /* --- 新增/修改部分 --- */
        height: 90px;              /* 1. 设置固定高度 (根据需要调整数值) */
        display: flex;             /* 2. 启用 Flex 布局 */
        flex-direction: column;    /* 3. 让内部元素垂直排列 (名字在上，数值在下) */
        justify-content: center;   /* 4. 让内容在垂直方向居中 */
        padding: 0px;              /* 5. 如果设置了固定高度，通常把 padding 设为 0 或很小 */
    }
    .reg-name {
        font-size: 24px; 
        font-weight: 800;
        color: var(--text-color);
        opacity: 0.9;
    }
    .reg-val {
        font-size: 24px;
        font-family: 'Source Code Pro', monospace;
        color: var(--primary-color);
        margin-top: 4px;
    }
    .reg-changed {
        background-color: rgba(255, 75, 75, 0.25) !important;
        border: 1px solid rgba(255, 75, 75, 0.6) !important;
    }
    
    /* Flag 标志位 */
    .flag-container {
        display: flex;
        justify-content: space-between;
        margin-top: 15px;
        gap: 10px;
    }
    .flag-card {
        background-color: var(--secondary-background-color);
        border: 1px solid rgba(128, 128, 128, 0.2);
        border-radius: 6px;
        padding: 8px;
        text-align: center;
        flex: 1; 
    }
    .flag-name { font-size: 20px; font-weight: bold; color: #888; }
    .flag-val { font-size: 24px; font-weight: bold; }
    .flag-changed { color: #ff4b4b; }

    /* PC & STAT 样式 */
    .pc-stat-container {
        display: flex;
        align-items: center;
        margin-bottom: 10px;
        font-family: 'Source Code Pro', monospace;
    }
    .info-label { font-size: 20px; font-weight: bold; color: #888; margin-right: 8px; }
    .info-val { font-size: 24px; font-weight: bold; color: var(--text-color); margin-right: 25px; }

    /* 隐藏 Streamlit 默认的外边距，让布局更紧凑 */
    .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
    }
</style>
""", unsafe_allow_html=True)

st.title("🖥️ Y86-64 处理器模拟演示")

# ==========================================
# 3. 文件选择与控制逻辑 (移出侧边栏)
# ==========================================

test_files = load_test_files()
if not test_files:
    st.error("未找到 './test' 文件夹！")
    st.stop()

# 修改：直接在主界面显示下拉框
# 使用列布局限制下拉框宽度，使其不至于太宽
col_file_select, _ = st.columns([1, 3])
with col_file_select:
    selected_file = st.selectbox("📂 选择测试文件 (Select Test Case)", test_files)

file_path = os.path.join("test", selected_file)

if 'current_file' not in st.session_state or st.session_state['current_file'] != selected_file:
    logs, source_code, pc_map = run_simulation(file_path)
    st.session_state['current_file'] = selected_file
    st.session_state['logs'] = logs
    st.session_state['source_code'] = source_code
    st.session_state['pc_map'] = pc_map
    st.session_state['step'] = 0

logs = st.session_state['logs']
total_steps = len(logs) - 1
step = st.session_state['step']

# --- 控制栏 ---
c1, c2, c3, c4, c5 = st.columns([0.8, 0.8, 0.8, 1, 4])
with c1: 
    if st.button("⏮️ 重置"): st.session_state['step'] = 0; st.rerun()
with c2: 
    if st.button("◀️ 上一步"): 
        if step > 0: st.session_state['step'] -= 1; st.rerun()
with c3: 
    if st.button("下一步 ▶️"): 
        if step < total_steps: st.session_state['step'] += 1; st.rerun()
with c4: 
    if st.button("全部执行 ⏭️"): st.session_state['step'] = total_steps; st.rerun()
with c5:
    new_step = st.slider("Timeline", 0, total_steps, step, label_visibility="collapsed")
    if new_step != step: st.session_state['step'] = new_step; st.rerun()

# ==========================================
# 4. 主界面布局 (三栏)
# ==========================================
curr_state = logs[st.session_state['step']]
prev_state = logs[st.session_state['step'] - 1] if st.session_state['step'] > 0 else curr_state

col_code, col_reg, col_mem = st.columns([1.6, 1.2, 1.2])

# --- 第一栏：代码与状态 ---
with col_code:
    st.subheader(f"Cycle: {step}")
    
    # 1. PC 和 STAT
    pc = curr_state['PC']
    stat_code = curr_state['STAT']
    stat_text = {1: "AOK", 2: "HLT", 3: "ADR", 4: "INS"}.get(stat_code, str(stat_code))
    
    st.markdown(f"""
    <div class="pc-stat-container">
        <span class="info-label">PC:</span>
        <span class="info-val">{format_hex(pc)}</span>
        <span class="info-label">STAT:</span>
        <span class="info-val">{stat_text}</span>
    </div>
    """, unsafe_allow_html=True)
    
    # 2. 汇编代码框 (HTML Component)
    highlight_idx = st.session_state['pc_map'].get(pc, -1)
    
    code_lines_html = ""
    for idx, line in enumerate(st.session_state['source_code']):
        line_clean = line.replace("<", "&lt;").replace(">", "&gt;") 
        if idx == highlight_idx:
            code_lines_html += f"<div id='highlight-target' class='code-line highlight-line'>➜ {line_clean}</div>"
        else:
            code_lines_html += f"<div class='code-line'>&nbsp;&nbsp;{line_clean}</div>"
    
    # 注入 HTML/JS
    st.components.v1.html(f"""
    <style>
        .code-box {{
            height: 520px;
            overflow-y: auto;
            background-color: #f0f2f6;
            padding: 10px;
            border-radius: 5px;
            font-family: 'Source Code Pro', monospace;
            font-size: 16px; 
            line-height: 1.5;
            color: #333;
            white-space: pre; /* 保持空格缩进 */
        }}
        .code-line {{ padding: 2px 4px; }}
        .highlight-line {{ background-color: #2e7bcf; color: white; display: block; }}
        ::-webkit-scrollbar {{ width: 8px; }}
        ::-webkit-scrollbar-thumb {{ background: #888; border-radius: 4px; }}
    </style>
    <div id="code-container" class="code-box">
        {code_lines_html}
    </div>
    <script>
        var target = document.getElementById("highlight-target");
        var container = document.getElementById("code-container");
        if (target && container) {{
            var topPos = target.offsetTop;
            container.scrollTop = topPos - container.clientHeight / 2 + target.clientHeight / 2;
        }}
    </script>
    """, height=550, scrolling=False)

    # 3. Flags
    cc = curr_state['CC']
    p_cc = prev_state['CC']
    flag_html = "<div class='flag-container'>"
    for flag in ['ZF', 'SF', 'OF']:
        val = cc[flag]
        changed = val != p_cc[flag]
        color_class = "flag-changed" if changed else ""
        flag_html += f"<div class='flag-card'><div class='flag-name'>{flag}</div><div class='flag-val {color_class}'>{val}</div></div>"
    flag_html += "</div>"
    st.markdown(flag_html, unsafe_allow_html=True)

# --- 第二栏：寄存器 ---
with col_reg:
    st.subheader("寄存器")
    reg_keys = list(curr_state['REG'].keys())
    r_cols = st.columns(2)
    for i, rname in enumerate(reg_keys):
        col_idx = i % 2 
        val = curr_state['REG'][rname]
        p_val = prev_state['REG'][rname]
        is_changed = val != p_val
        css_class = "reg-card reg-changed" if is_changed else "reg-card"
        card_html = f"<div class='{css_class}'><div class='reg-name'>{rname}</div><div class='reg-val'>{format_hex(val)}</div></div>"
        with r_cols[col_idx]:
            st.markdown(card_html, unsafe_allow_html=True)

# --- 第三栏：内存 ---
with col_mem:
    st.subheader("内存")
    mem_dict = curr_state['MEM']
    
    if mem_dict:
        data = []
        sorted_keys = sorted([int(k) for k in mem_dict.keys()])
        for k in sorted_keys:
            data.append({
                "Addr": format_hex(k),
                "Value": format_hex(mem_dict[str(k)])
            })
        
        df = pd.DataFrame(data)
        
        st.markdown(f"""
        <div style="height: 800px; overflow-y: auto; border: 1px solid rgba(49, 51, 63, 0.2); border-radius: 0.25rem;">
            <style>
                /* 修改：调大内存字体 (原16px -> 20px) */
                table.mem-table {{ width: 100%; border-collapse: collapse; font-size: 20px; }}
                table.mem-table th {{ 
                    position: sticky; top: 0; 
                    background-color: var(--secondary-background-color); 
                    color: var(--text-color);
                    padding: 12px; 
                    text-align: left; 
                    border-bottom: 2px solid rgba(49, 51, 63, 0.2);
                    z-index: 1;
                }}
                table.mem-table td {{ 
                    padding: 12px; 
                    border-bottom: 1px solid rgba(49, 51, 63, 0.1); 
                    font-family: 'Source Code Pro', monospace;
                    color: var(--text-color);
                }}
            </style>
            {df.to_html(index=False, classes='mem-table', border=0)}
        </div>
        """, unsafe_allow_html=True)
    else:
        st.markdown("<div style='color:grey; padding:20px; text-align:center;'>内存未初始化</div>", unsafe_allow_html=True)