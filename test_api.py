from dotenv import load_dotenv
from openai import OpenAI
import os

# 手动指定.env文件路径（关键！）
load_dotenv(dotenv_path="D:\\毕设\\.env")  # 绝对路径，避免找不到

client = OpenAI(
    api_key=os.getenv("DOUBAO_API_KEY"),
    base_url=os.getenv("DOUBAO_BASE_URL")
)

try:
    response = client.chat.completions.create(
        model=os.getenv("DOUBAO_MODEL"),
        messages=[
            {"role": "user", "content": "你好，测试一下"}
        ]
    )
    print("✅ API调用成功：", response.choices[0].message.content)
    # 打印加载的配置，验证是否正确
    print("🔍 加载的API密钥：", os.getenv("DOUBAO_API_KEY")[:6] + "..." )  # 只显示前6位，避免泄露
    print("🔍 加载的模型名：", os.getenv("DOUBAO_MODEL"))
except Exception as e:
    print("❌ API调用失败：", str(e))