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
# 2. 页面设置与 CSS (修复版)
# ==========================================
st.set_page_config(page_title="Y86-64 Simulator", layout="wide")

st.markdown("""
<style>
    /* 1. 修复顶部遮挡问题 (关键修改) */
    .block-container {
        padding-top: 3.5rem !important; /* 从 1rem 改为 3.5rem，避开顶部 Header */
        padding-bottom: 0rem !important;
    }
    
    /* 2. 全局字体 */
    body { font-family: 'Inter', sans-serif; }
    
    /* 3. 工具栏垂直对齐 */
    div[data-testid="column"] {
        display: flex;
        align-items: center; 
        padding: 0 4px !important;
    }
    
    /* 4. 标题样式 */
    .toolbar-title {
        font-size: 34px;
        font-weight: 800;
        white-space: nowrap;
        margin: 0;
        color: #333;
        line-height: 1.5;
    }

/* 5. 按钮样式 */
    .stButton button {
        height: 3.2rem;
        padding: 0 5px;      /* 减小内边距，防止文字过长换行 */
        width: 100%;         /* 关键：强制按钮撑满整个列宽 */
        min-width: 120px;     /* 保证最小宽度 */
        font-weight: 600;
        border-radius: 6px;
        background-color: var(--secondary-background-color);
        border: 1px solid rgba(128, 128, 128, 0.2);
        transition: all 0.2s;
    }
    .stButton button:hover {
        border-color: #2e7bcf;
        color: #2e7bcf;
    }
    .stButton { margin: 0 !important; }

    /* 6. 下拉框紧凑化 */
    div[data-baseweb="select"] > div {
        min-height: 2.8rem;
        padding-top: 0;
        padding-bottom: 0;
    }

    /* 寄存器/Flag/PC 样式保持不变... */
    .reg-card {
        background-color: var(--secondary-background-color);
        border: 1px solid rgba(128, 128, 128, 0.15);
        border-radius: 8px;
        margin-bottom: 8px;
        text-align: center;
        height: 90px;
        display: flex;
        flex-direction: column;
        justify-content: center;
        box-shadow: 0 2px 4px rgba(0,0,0,0.03);
    }
    .reg-name { font-size: 24px; font-weight: 700; color: var(--text-color); opacity: 0.7; margin-bottom: 4px; text-transform: lowercase; }
    .reg-val { font-size: 22px; font-family: 'Source Code Pro', monospace; color: #2e7bcf; font-weight: 600; }
    .reg-changed { background-color: rgba(255, 75, 75, 0.08) !important; border: 1px solid rgba(255, 75, 75, 0.3) !important; position: relative; }
    .reg-changed::after { content: "•"; position: absolute; top: 2px; right: 6px; color: #ff4b4b; font-size: 20px; }

    .flag-container { display: flex; justify-content: space-between; margin-top: 15px; gap: 12px; }
    .flag-card { background-color: var(--secondary-background-color); border: 1px solid rgba(128, 128, 128, 0.2); border-radius: 20px; padding: 6px 0; text-align: center; flex: 1; display: flex; flex-direction: row; justify-content: center; align-items: center; gap: 8px; box-shadow: 0 1px 2px rgba(0,0,0,0.02); }
    .flag-name { font-size: 16px; font-weight: bold; color: #888; }
    .flag-val { font-size: 20px; font-weight: 800; color: var(--text-color); }
    .flag-changed { color: #ff4b4b; }

    .pc-stat-wrapper { display: flex; gap: 15px; margin-bottom: 12px; }
    .stat-badge { background-color: rgba(46, 123, 207, 0.08); border-left: 4px solid #2e7bcf; border-radius: 4px; padding: 8px 16px; display: flex; align-items: center; gap: 10px; flex: 1; }
    .info-label { font-size: 16px; font-weight: 600; color: #555; letter-spacing: 0.5px; }
    .info-val { font-size: 20px; font-weight: 700; font-family: 'Source Code Pro', monospace; color: #333; }
</style>
""", unsafe_allow_html=True)

# ==========================================
# 3. 顶部工具栏 (整合所有控件到一行)
# ==========================================

test_files = load_test_files()
if not test_files:
    st.error("未找到 './test' 文件夹！")
    st.stop()

# 定义单行布局：[标题(1.5) | 下拉框(2) | 按钮组(2) | 滑块(3.5)]
toolbar_cols = st.columns([1.5, 1.2, 0.6, 0.6, 0.6, 0.8, 3.0])

# 1. 标题
with toolbar_cols[0]:
    st.markdown("<div class='toolbar-title'>🖥️ Y86-64 处理器模拟</div>", unsafe_allow_html=True)

# 2. 文件选择 (去掉 Label)
with toolbar_cols[1]:
    selected_file = st.selectbox("文件", test_files, label_visibility="collapsed")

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

# 3. 按钮组
with toolbar_cols[2]:
    if st.button("⏮️重置", help="重置"): st.session_state['step'] = 0; st.rerun()
with toolbar_cols[3]:
    if st.button("◀️上一步", help="上一步"): 
        if step > 0: st.session_state['step'] -= 1; st.rerun()
with toolbar_cols[4]:
    if st.button("▶️下一步", help="下一步"): 
        if step < total_steps: st.session_state['step'] += 1; st.rerun()
with toolbar_cols[5]:
    if st.button("⏭️全部执行", help="全部执行"): st.session_state['step'] = total_steps; st.rerun()

# 4. 时间轴滑块
with toolbar_cols[6]:
    new_step = st.slider("Timeline", 0, total_steps, step, label_visibility="collapsed")
    if new_step != step: st.session_state['step'] = new_step; st.rerun()

st.divider() # 分割线

# ==========================================
# 4. 主界面布局
# ==========================================
curr_state = logs[st.session_state['step']]
prev_state = logs[st.session_state['step'] - 1] if st.session_state['step'] > 0 else curr_state

col_code, col_reg, col_mem = st.columns([2.2, 1.0, 0.8])

# --- 第一栏：代码与状态 ---
with col_code:
    pc = curr_state['PC']
    stat_code = curr_state['STAT']
    stat_text = {1: "AOK", 2: "HLT", 3: "ADR", 4: "INS"}.get(stat_code, str(stat_code))
    
    # 状态栏
    st.markdown(f"""
    <div class="pc-stat-wrapper">
        <div class="stat-badge">
            <span class="info-label">CYCLE</span>
            <span class="info-val">{step}</span>
        </div>
        <div class="stat-badge">
            <span class="info-label">PC</span>
            <span class="info-val">{format_hex(pc)}</span>
        </div>
        <div class="stat-badge" style="border-left-color: {'#28a745' if stat_code==1 else '#dc3545'};">
            <span class="info-label">STAT</span>
            <span class="info-val">{stat_text}</span>
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    # 汇编代码框
    highlight_idx = st.session_state['pc_map'].get(pc, -1)
    
    code_lines_html = ""
    for idx, line in enumerate(st.session_state['source_code']):
        line_clean = line.replace("<", "&lt;").replace(">", "&gt;") 
        if idx == highlight_idx:
            code_lines_html += f"<div id='highlight-target' class='code-line highlight-line'>➜ {line_clean}</div>"
        else:
            code_lines_html += f"<div class='code-line'>&nbsp;&nbsp;{line_clean}</div>"
    
    st.components.v1.html(f"""
    <style>
        .code-box {{
            height: 700px;
            overflow-y: auto;
            background-color: #f8f9fa; 
            padding: 15px;
            border-radius: 8px;
            border: 1px solid rgba(0,0,0,0.05);
            font-family: 'Source Code Pro', monospace;
            font-size: 16px; 
            line-height: 1.6;
            color: #2c3e50;
            white-space: pre; 
        }}
        .code-line {{ padding: 2px 6px; border-radius: 4px; }}
        .highlight-line {{ 
            background-color: #e3f2fd; 
            color: #0d47a1; 
            font-weight: bold;
            border-left: 3px solid #2e7bcf;
            display: block; 
        }}
        ::-webkit-scrollbar {{ width: 8px; }}
        ::-webkit-scrollbar-thumb {{ background: #cbd5e0; border-radius: 4px; }}
        ::-webkit-scrollbar-track {{ background: transparent; }}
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
    """, height=700, scrolling=False)

    # Flags
    cc = curr_state['CC']
    p_cc = prev_state['CC']
    flag_html = "<div class='flag-container'>"
    for flag in ['ZF', 'SF', 'OF']:
        val = cc[flag]
        changed = val != p_cc[flag]
        color_class = "flag-changed" if changed else ""
        flag_html += f"<div class='flag-card'><span class='flag-name'>{flag}</span><span class='flag-val {color_class}'>{val}</span></div>"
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
        <div style="height: 800px; overflow-y: auto; border: 1px solid rgba(49, 51, 63, 0.2); border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.02);">
            <style>
                table.mem-table {{ width: 100%; border-collapse: collapse; font-size: 20px; }}
                table.mem-table th {{ 
                    position: sticky; top: 0; 
                    background-color: #f1f3f5;
                    color: #495057;
                    padding: 12px; 
                    text-align: left; 
                    border-bottom: 2px solid #dee2e6;
                    z-index: 1;
                    font-weight: 600;
                }}
                table.mem-table td {{ 
                    padding: 10px 12px; 
                    border-bottom: 1px solid #f0f0f0; 
                    font-family: 'Source Code Pro', monospace;
                    color: #333;
                }}
                table.mem-table tr:nth-child(even) {{ background-color: #fafafa; }}
            </style>
            {df.to_html(index=False, classes='mem-table', border=0)}
        </div>
        """, unsafe_allow_html=True)
    else:
        st.markdown("<div style='color:grey; padding:20px; text-align:center; border:1px dashed #ccc; border-radius:8px;'>内存未初始化</div>", unsafe_allow_html=True)