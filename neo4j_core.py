import neo4j
from config import NEO4J_CONFIG

class Neo4jMedicalHandler:
    # ========== 保留原有：Neo4j连接/关闭/基础查询 ==========
    def __init__(self):
        self.driver = neo4j.GraphDatabase.driver(
            NEO4J_CONFIG["uri"],
            auth=(NEO4J_CONFIG["username"], NEO4J_CONFIG["password"])
        )
        self.session = None

    def connect(self):
        if not self.session:
            self.session = self.driver.session()
        return self.session

    def close(self):
        if self.session:
            self.session.close()
        self.driver.close()

    def execute_query(self, query, parameters=None):
        try:
            self.connect()
            result = self.session.run(query, parameters or {})
            return [record.data() for record in result]
        except Exception as e:
            print(f"Neo4j查询失败: {str(e)}")
            return []

    # ========== 新增：仅适配CSV的实体/关系查询 ==========
    def query_entity_relation(self, entity_name, entity_type, relation_type):
        """
        核心查询函数：根据LLM提取的「实体名+实体类型+关系类型」查询Neo4j
        :param entity_name: LLM提取的实体名（如：普通感冒）
        :param entity_type: LLM提取的实体类型（仅：疾病/症状/高危因素/多发群体）
        :param relation_type: LLM提取的关系类型（仅：表现为/存在高危因素/多发于/查属性）
        :return: 结构化查询结果（方便LLM组织语言）
        """
        # 1. 按关系类型匹配Cypher语句（仅CSV相关）
        cypher_map = {
            # 疾病→表现为→症状
            "表现为": f"""
            MATCH (d:疾病{{疾病名: '{entity_name}'}})-[:表现为]->(s:症状)
            RETURN '症状' AS 关联实体类型, collect(s.症状名) AS 关联实体列表
            """,
            # 疾病→存在高危因素→高危因素
            "存在高危因素": f"""
            MATCH (d:疾病{{疾病名: '{entity_name}'}})-[:存在高危因素]->(r:高危因素)
            RETURN '高危因素' AS 关联实体类型, collect(r.高危因素名) AS 关联实体列表
            """,
            # 疾病→多发于→多发群体
            "多发于": f"""
            MATCH (d:疾病{{疾病名: '{entity_name}'}})-[:多发于]->(g:多发群体)
            RETURN '多发群体' AS 关联实体类型, collect(g.群体名) AS 关联实体列表
            """,
            # 查疾病属性（简介/常见程度/治疗周期）
            "查属性": f"""
            MATCH (d:疾病{{疾病名: '{entity_name}'}})
            RETURN '疾病属性' AS 关联实体类型, 
                   {{简介:d.简介, 常见程度:d.常见程度, 治疗周期:d.治疗周期}} AS 关联实体列表
            """
        }

        # 2. 执行查询并格式化结果
        cypher = cypher_map.get(relation_type, "")
        if not cypher:
            return {"错误": f"不支持查询{relation_type}类型的关系"}
        
        result = self.execute_query(cypher)
        if not result:
            return {
                "实体名": entity_name,
                "实体类型": entity_type,
                "关系类型": relation_type,
                "关联实体类型": "",
                "关联实体列表": ["无相关数据"]
            }
        
        # 3. 整理成LLM易处理的格式
        return {
            "实体名": entity_name,
            "实体类型": entity_type,
            "关系类型": relation_type,
            "关联实体类型": result[0]["关联实体类型"],
            "关联实体列表": result[0]["关联实体列表"] if result[0]["关联实体列表"] else ["无相关数据"]
        }