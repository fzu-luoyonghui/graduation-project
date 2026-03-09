"""
test_llm.py - 单独测试豆包LLM API连通性（适配UUID格式API Key）
功能：验证API Key、Base URL、模型名是否配置正确，排除主程序干扰
"""
from dotenv import load_dotenv
import os
from openai import OpenAI

# ===================== 第一步：加载.env配置 =====================
# 加载.env文件中的密钥和配置（必须和主程序用同一个.env）
load_dotenv()

# 读取配置（和llm_core.py保持一致）
API_KEY = os.getenv("DOUBAO_API_KEY")
# 读取.env里的BASE_URL，优先用配置文件，没有再用默认（豆包开放平台）
BASE_URL = os.getenv("DOUBAO_BASE_URL", "https://api.doubao.com/v1/chat/completions")
MODEL_NAME = os.getenv("DOUBAO_MODEL", "doubao-seed-2-0-pro")  # 你选的模型名

# 打印配置（方便排查，确认是否读取正确）
print("=== 当前配置信息 ===")
print(f"API Key（隐藏后）：{API_KEY[:8]}...{API_KEY[-4:]}")  # 只显示头尾，保护密钥
print(f"Base URL：{BASE_URL}")
print(f"模型名：{MODEL_NAME}")
print("====================\n")

# ===================== 第二步：初始化LLM客户端 =====================
try:
    client = OpenAI(
        api_key=API_KEY,
        base_url=BASE_URL
    )
    print("✅ LLM客户端初始化成功！")
except Exception as e:
    print(f"❌ LLM客户端初始化失败：{str(e)}")
    exit(1)  # 初始化失败直接退出

# ===================== 第三步：测试API调用 =====================
# 测试问题（和主程序一致，提取普通感冒的症状）
test_question = "普通感冒有哪些症状？"

# 系统提示词（和llm_core.py的提取逻辑一致）
system_prompt = """
你是医疗实体关系提取专家，仅处理以下范围的信息，严格遵守规则：
1. 可提取的实体类型：仅「疾病/症状/高危因素/多发群体」；
2. 可提取的关系类型：
   - 当用户问“XX疾病有哪些症状”→关系类型填「表现为」；
   - 当用户问“XX疾病的高危因素”→关系类型填「存在高危因素」；
   - 当用户问“XX疾病多发于哪些人”→关系类型填「多发于」；
   - 当用户问“XX疾病的简介/治疗周期”→关系类型填「查属性」；
3. 输出格式：仅JSON，不要任何额外文字，示例：
   - 用户问：普通感冒有哪些症状？→{"entity_name":"普通感冒","entity_type":"疾病","relation_type":"表现为"}
"""

try:
    # 调用LLM提取实体/关系
    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": test_question}
        ],
        temperature=0.1,
        response_format={"type": "json_object"}  # 强制返回JSON
    )

    # 解析结果
    extract_result = response.choices[0].message.content
    print("✅ API调用成功！")
    print("📌 LLM提取结果：")
    print(extract_result)

except Exception as e:
    print(f"❌ API调用失败：{str(e)}")
    # 常见错误提示（帮你快速定位）
    if "invalid api key" in str(e).lower():
        print("💡 原因：API Key错误/过期，请核对.env里的DOUBAO_API_KEY")
    elif "model not found" in str(e).lower():
        print("💡 原因：模型名错误/未开通，请核对DOUBAO_MODEL或火山控制台的模型开通状态")
    elif "connection" in str(e).lower():
        print("💡 原因：网络连接失败，请切换手机热点或配置代理")
    elif "quota" in str(e).lower():
        print("💡 原因：免费额度用完，请去火山控制台领取额度")