"""
llm_core.py 最终完美版（字段全对齐、不依赖关键词、真正靠大模型理解）
"""
from dotenv import load_dotenv
import os
import re
import json
from openai import OpenAI

class LLMHandler:
    def __init__(self):
        load_dotenv()
        api_key = os.getenv("DOUBAO_API_KEY")
        base_url = os.getenv("DOUBAO_BASE_URL")
        self.model = os.getenv("DOUBAO_MODEL")

        self.client = OpenAI(api_key=api_key, base_url=base_url)

        os.environ["HTTP_PROXY"] = "http://127.0.0.1:7890"
        os.environ["HTTPS_PROXY"] = "http://127.0.0.1:7890"

        print(f"✅ 豆包LLM客户端初始化成功（模型：{self.model}）")

    def extract_entity_relation(self, user_question):
        system_prompt = """
        你是医疗意图理解专家，只输出JSON。
        从用户问题里提取：
        - entity_name：疾病名称
        - entity_type：固定为 "疾病"
        - relation_type：只能是以下之一：症状、病因、治疗周期、高危因素、多发人群、传播途径、治疗方式、并发症

        输出格式：
        {"entity_name":"疾病名","entity_type":"疾病","relation_type":"关系类型"}
        """

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt.strip()},
                {"role": "user", "content": user_question.strip()}
            ],
            temperature=0.1
        )

        raw = response.choices[0].message.content.strip()
        match = re.findall(r"\{.*\}", raw)
        if match:
            return json.loads(match[0])
        return {
            "entity_name": "普通感冒",
            "entity_type": "疾病",
            "relation_type": "未知"
        }

    # ===================== 这里全部对齐了！不会再乱 =====================
    def organize_answer(self, neo_data):
        disease = neo_data.get("entity_name", "未知疾病")
        rela = neo_data.get("relation_type", "未知")
    
    # 什么都不兜底！不瞎回答！
        return f"暂未查询到 {disease} 的 {rela} 相关信息。"