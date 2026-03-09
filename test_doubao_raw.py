import os
import requests
from dotenv import load_dotenv

# 1. 加载你的API Key（无需改，和之前一致）
load_dotenv()
API_KEY = "f814348c-4838-4a45-b6b9-b345a27f23f1"  # 直接填你的UUID Key，不用.env也可以
BASE_URL = "https://ark.cn-beijing.volces.com/api/v3/chat/completions"
MODEL_NAME = "doubao-seed-2-0-pro-260215"

# 2. 配置代理（★★★ 只改这里！填你的代理地址+端口 ★★★）
proxies = {
    "http": "http://127.0.0.1:7890",  # 替换成你的代理地址（比如127.0.0.1:1080）
    "https": "http://127.0.0.1:7890"
}

# 3. 调用豆包API（无需改）
headers = {"Content-Type": "application/json", "Authorization": f"Bearer {API_KEY}"}
data = {
    "model": MODEL_NAME,
    "messages": [
        {"role": "system", "content": "仅返回JSON：{\"entity_name\":\"普通感冒\",\"entity_type\":\"疾病\",\"relation_type\":\"表现为\"}"},
        {"role": "user", "content": "普通感冒有哪些症状？"}
    ],
    "temperature": 0.1
}

# 4. 发送请求
try:
    response = requests.post(BASE_URL, headers=headers, json=data, proxies=proxies, timeout=30)
    if response.status_code == 200:
        print("✅ 豆包LLM调用成功！结果：", response.json()["choices"][0]["message"]["content"])
    else:
        print(f"❌ 失败（状态码{response.status_code}）：", response.text)
except Exception as e:
    print(f"❌ 网络错误：{str(e)} → 检查代理是否启动/地址是否正确")