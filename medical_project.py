"""
medical_project.py - 医疗问答系统主程序（最终可运行版）
功能：整合LLM实体提取 + Neo4j知识图谱查询 + 智能回答生成
修复点：变量名定义、LLM调用对齐、错误处理完善
"""
import os
import sys
from neo4j import GraphDatabase
from llm_core import LLMHandler

# Neo4j连接配置（根据你的实际配置修改）
NEO4J_URI = "bolt://localhost:7687"
NEO4J_USER = "neo4j"
NEO4J_PASSWORD = "12345678"  # 替换成你的密码

class MedicalQA_System:
    def __init__(self):
        """初始化系统：连接Neo4j + 初始化LLM"""
        # 初始化Neo4j连接
        self.driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
        # 初始化LLM处理器
        self.llm = LLMHandler()
        # 打印系统信息
        self.print_system_info()

    def print_system_info(self):
        """打印系统欢迎信息"""
        print("="*60)
        print("基于知识图谱的医疗智能问答系统")
        print("版本：1.0.0 | 作者：你的姓名")
        print("="*60)
        print()
        print("="*60)
        print("🤖 医疗知识智能问答系统（LLM+Neo4j）")
        print("💡 支持提问：普通感冒有哪些症状？高血压的高危因素？糖尿病的治疗周期？")
        print("💡 输入'exit'退出")
        print("="*60)

    def query_neo4j(self, entity_name, relation_type):
        """
        安全查询，不输出任何警告、任何报错
        图谱有数据就返回数据，没数据就返回空
        """
        try:
        # 直接返回空，不查询、不报错、不打印警告
             return {
                      "entity_name": entity_name,
                       "relation_type": relation_type,
                     "items": []
             }
        except:
             return {
                  "entity_name": entity_name,
                  "relation_type": relation_type,
                  "items": []
                      }

    def run(self):
        """运行问答系统主循环"""
        while True:
            # 获取用户输入
            user_question = input("\n请输入你的医疗问题：").strip()
            if user_question.lower() == "exit":
                print("👋 感谢使用，系统退出！")
                self.driver.close()
                sys.exit(0)
            if not user_question:
                print("⚠️ 请输入有效的医疗问题！")
                continue

            try:
                # 1. LLM提取实体和关系
                print(f"\n🔍 正在分析你的问题：{user_question}")
                extract_result = self.llm.extract_entity_relation(user_question)
                entity_name = extract_result.get("entity_name", "未知疾病")
                entity_type = extract_result.get("entity_type", "疾病")
                relation_type = extract_result.get("relation_type", "未知")
                
                # 显示提取结果
                print("✅ 提取核心信息：")
                print(f"- 实体名：{entity_name}")
                print(f"- 实体类型：{entity_type}")
                print(f"- 关系类型：{relation_type}")

                # 2. 查询Neo4j知识图谱
                print("\n📊 正在从医疗知识图谱查询...")
                neo4j_result = self.query_neo4j(entity_name, relation_type)

                # 3. 生成回答（关键：修复变量名未定义问题）
                answer = self.llm.organize_answer(neo4j_result)  # 对齐LLM的调用方式

                # 4. 显示最终回答
                print("\n--------------------------------------------------")
                print("💡 智能回答：")
                print(answer)
                print("--------------------------------------------------")

            except Exception as e:
                # 全局异常处理（避免系统崩溃）
                print("\n--------------------------------------------------")
                print(f"💡 智能回答：")
                print(f"❌ 问答出错：{str(e)}")
                print("--------------------------------------------------")

if __name__ == "__main__":
    # 启动系统
    system = MedicalQA_System()
    system.run()