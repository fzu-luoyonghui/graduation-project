"""
医疗知识问答系统 - 配置文件
文件名: config.py
"""
import sys
import io
import os

# ========== 全局中文编码配置（终极解决方案） ==========
# Python 3.7+ 推荐方案
if sys.version_info >= (3, 7):
    sys.stdout.reconfigure(encoding='utf-8')
else:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# 创建必要目录
for dir_path in ["./data", "./logs", "./exports"]:
    if not os.path.exists(dir_path):
        os.makedirs(dir_path)

# ========== Neo4j数据库配置 ==========
NEO4J_CONFIG = {
    "uri": "bolt://localhost:7687",  # 优先用bolt协议
    "username": "neo4j",
    "password": "12345678",  # 替换为你的Neo4j密码
    "database": "neo4j"
}

# ========== 项目配置 ==========
PROJECT_CONFIG = {
    "name": "基于知识图谱的医疗智能问答系统",
    "author": "你的姓名",
    "version": "1.0.0",
    "description": "毕业设计：支持症状查疾病、疾病查药物/科室/医生的智能问答系统"
}

# ========== 路径配置 ==========
DATA_PATHS = {
    "sample_data": "./data/medical_sample.csv",
    "export_path": "./exports/",
    "logs": "./logs/medical_qa.log"
}