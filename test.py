import streamlit as st
import json
import os
import hashlib
import time
import mimetypes
import shutil

# --- 1. 云端环境适配配置 ---

# 获取当前脚本所在目录
current_dir = os.path.dirname(os.path.abspath(__file__))

# 数据库文件路径
USER_DB_FILE = os.path.join(current_dir, "users.json")

# 强制指定上传目录 (云端不支持用户自选路径)
UPLOAD_DIR = os.path.join(current_dir, "uploads")

# 自动创建目录
if not os.path.exists(UPLOAD_DIR):
    try:
        os.makedirs(UPLOAD_DIR)
    except Exception as e:
        st.error(f"初始化目录失败: {e}")

# 尝试导入 pandas
try:
    import pandas as pd

    HAS_PANDAS = True
except ImportError:
    HAS_PANDAS = False


# --- 2. 工具函数 ---

def make_hashes(password):
    return hashlib.sha256(str.encode(password)).hexdigest()


def check_hashes(password, hashed_text):
    return make_hashes(password) == hashed_text


def load_users():
    # 如果文件不存在，创建一个默认管理员
    if not os.path.exists(USER_DB_FILE):
        default_data = {"admin": make_hashes("123456")}
        try:
            with open(USER_DB_FILE, "w") as f:
                json.dump(default_data, f)
        except:
            return default_data  # 如果写入失败，返回内存数据
        return default_data

    try:
        with open(USER_DB_FILE, "r") as f:
            return json.load(f)
    except:
        return {}


def save_user(username, password):
    users = load_users()
    users[username] = make_hashes(password)
    with open(USER_DB_FILE, "w") as f:
        json.dump(users, f)


# --- 3. 初始化 Session State ---

if 'logged_in' not in st.session_state:
    st.session_state.logged_in = False
if 'user_name' not in st.session_state:
    st.session_state.user_name = ""
if 'current_page' not in st.session_state:
    st.session_state.current_page = "login"


# --- 4. 登录/注册页面逻辑 ---

def login_page():
    st.title("☁️ 云端文件助手")
    st.caption("Streamlit Cloud 部署版")

    with st.form(key='login_form'):
        username = st.text_input("用户名")
        password = st.text_input("密码", type="password")
        submit_login = st.form_submit_button("登录")

    if submit_login:
        users = load_users()
        if username in users and check_hashes(password, users[username]):
            st.session_state.logged_in = True
            st.session_state.user_name = username
            st.success(f"欢迎, {username}!")
            time.sleep(0.5)
            st.rerun()
        else:
            st.error("用户名或密码错误")

    st.write("---")
    if st.button("注册新账号"):
        st.session_state.current_page = "register"
        st.rerun()

    with st.expander("测试账号"):
        st.code("用户名: admin\n密码: 123456")


def register_page():
    st.title("注册新用户")
    with st.form(key='register_form'):
        new_user = st.text_input("用户名")
        new_pw = st.text_input("密码", type="password")
        confirm_pw = st.text_input("确认密码", type="password")
        submit_reg = st.form_submit_button("注册")

    if submit_reg:
        users = load_users()
        if not new_user or not new_pw:
            st.warning("不能为空")
        elif new_user in users:
            st.error("用户已存在")
        elif new_pw != confirm_pw:
            st.error("两次密码不一致")
        else:
            save_user(new_user, new_pw)
            st.success("注册成功！")
            time.sleep(1)
            st.session_state.current_page = "login"
            st.rerun()

    st.write("---")
    if st.button("返回登录"):
        st.session_state.current_page = "login"
        st.rerun()


# --- 5. 文件预览与删除逻辑 ---

def render_file_preview(file_path):
    file_name = os.path.basename(file_path)
    try:
        file_size = os.path.getsize(file_path) / 1024
    except:
        file_size = 0

    st.subheader(f"📄 {file_name}")
    st.caption(f"大小: {file_size:.2f} KB")

    col1, col2 = st.columns([1, 1])

    with col1:
        try:
            with open(file_path, "rb") as f:
                st.download_button(
                    label="⬇️ 下载文件",
                    data=f,
                    file_name=file_name,
                    mime=mimetypes.guess_type(file_path)[0],
                    use_container_width=True
                )
        except FileNotFoundError:
            st.error("文件可能已被删除")

    with col2:
        with st.expander("🗑️ 删除"):
            st.warning("确定删除吗？云端删除无法恢复。")
            if st.button("确认删除", key=f"del_{file_name}", type="primary", use_container_width=True):
                try:
                    os.remove(file_path)
                    st.success("已删除")
                    time.sleep(0.5)
                    st.rerun()
                except Exception as e:
                    st.error(f"删除失败: {e}")

    st.divider()

    # 预览内容
    _, ext = os.path.splitext(file_name)
    ext = ext.lower()

    try:
        if ext in ['.png', '.jpg', '.jpeg', '.gif']:
            st.image(file_path, use_column_width=True)
        elif ext in ['.csv'] and HAS_PANDAS:
            st.dataframe(pd.read_csv(file_path))
        elif ext in ['.txt', '.py', '.json', '.md']:
            with open(file_path, "r", encoding='utf-8', errors='ignore') as f:
                st.code(f.read())
        else:
            st.info("此文件类型不支持预览，请直接下载。")
    except Exception as e:
        st.warning(f"无法预览内容: {e}")


# --- 6. 主应用逻辑 ---

def main_app():
    # 侧边栏导航
    with st.sidebar:
        st.header(f"👤 {st.session_state.user_name}")
        st.info("💡 提示: Streamlit Cloud 重启后数据会重置，请及时下载重要文件。")
        st.divider()

        # 获取文件列表
        if not os.path.exists(UPLOAD_DIR):
            os.makedirs(UPLOAD_DIR)

        try:
            all_files = [f for f in os.listdir(UPLOAD_DIR)
                         if os.path.isfile(os.path.join(UPLOAD_DIR, f))]
        except:
            all_files = []

        nav_options = ["📤 上传文件"] + all_files
        selection = st.radio("功能导航", nav_options)

        st.divider()
        if st.button("退出登录"):
            st.session_state.logged_in = False
            st.rerun()

    # 主界面路由
    if selection == "📤 上传文件":
        st.title("📤 云端上传")
        st.write("文件将保存至临时服务器目录。")

        uploaded_file = st.file_uploader("选择文件", accept_multiple_files=False)

        if uploaded_file is not None:
            save_path = os.path.join(UPLOAD_DIR, uploaded_file.name)

            # 显示文件信息
            st.success(f"准备保存: {uploaded_file.name}")

            if st.button("开始上传"):
                try:
                    with open(save_path, "wb") as f:
                        f.write(uploaded_file.getbuffer())
                    st.balloons()  # 撒花特效
                    st.success("上传成功！")
                    time.sleep(1)
                    st.rerun()
                except Exception as e:
                    st.error(f"上传失败: {e}")

    else:
        # 文件浏览模式
        file_path = os.path.join(UPLOAD_DIR, selection)
        if os.path.exists(file_path):
            render_file_preview(file_path)
        else:
            st.warning("文件不存在，请刷新列表。")
            if st.button("刷新"):
                st.rerun()


# --- 7. 程序入口 ---

if __name__ == "__main__":
    if st.session_state.logged_in:
        main_app()
    else:
        if st.session_state.current_page == "login":
            login_page()
        elif st.session_state.current_page == "register":
            register_page()