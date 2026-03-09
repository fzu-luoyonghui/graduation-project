# -*- coding: utf-8 -*-
"""
纯净版数据导入脚本：仅处理CSV中存在的节点和关系，无任何额外内容
修复：MERGE语法 + 缩进 + Neo4j ResultConsumedError 所有错误
"""
import csv
from neo4j import GraphDatabase, basic_auth
import config

class Neo4jHandler:
    def __init__(self):
        self.supported_labels = ["疾病"]
        self.driver = GraphDatabase.driver(
            uri="bolt://localhost:7687",
            auth=basic_auth("neo4j", "12345678"),  # 你的密码
            database="neo4j"  # 你的数据库
    )
    
    def close(self):
        """关闭Neo4j连接"""
        if self.driver:
            self.driver.close()
    
    def execute(self, cypher, params=None):
        """执行Cypher语句，封装异常处理 + 避免结果被消费"""
        try:
            with self.driver.session() as session:
                result = session.run(cypher, params or {})
                # 立即提取所有记录，避免后续迭代时结果被消费
                return list(result)
        except Exception as e:
            print(f"❌ 执行Cypher失败：{cypher[:50]}... | 错误：{str(e)}")
            return []
    
    def clear_all(self):
        """清空所有数据"""
        try:
            self.execute("MATCH (n) DETACH DELETE n")
            print("✅ 已清空旧数据")
        except Exception as e:
            print(f"❌ 清空数据失败：{str(e)}")
    
    def import_nodes_from_csv(self, csv_path):
        """仅导入CSV中的疾病节点（修复MERGE参数语法错误）"""
        node_count = 0
        try:
            with open(csv_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                # 打印CSV字段名，确认字段匹配
                print(f"📌 CSV字段列表：{reader.fieldnames}")
                
                for row_num, row in enumerate(reader, 1):
                    node_type = row.get("节点类型", "").strip()
                    # 只处理CSV中存在的疾病节点
                    if node_type != "疾病":
                        continue
                    
                    node_name = row.get("节点名称", "").strip()
                    if not node_name:
                        print(f"⚠️  第{row_num}行：节点名称为空，跳过")
                        continue
                    
                    # 提取CSV中的9个属性+节点名称（唯一标识）
                    props = {
                        "疾病名": node_name,  # 唯一标识（必须有值）
                        "简介": row.get("属性值1", "").strip(),
                        "常见程度": row.get("属性值2", "").strip(),
                        "治疗周期": row.get("属性值3", "").strip(),
                        "高危因素": row.get("属性值4", "").strip(),
                        "多发地区": row.get("属性值5", "").strip(),
                        "临床症状": row.get("属性值6", "").strip(),
                        "辅助检查": row.get("属性值7", "").strip(),
                        "多发群体": row.get("属性值8", "").strip(),
                        "发病率": row.get("属性值9", "").strip()
                    }
                    # 过滤空属性（只保留有值的）
                    props = {k: v for k, v in props.items() if v}
                    
                    # ========== 修复核心：MERGE+SET 正确语法 ==========
                    # 1. 构建匹配条件（仅匹配唯一标识：疾病名）
                    match_str = f"(n:疾病 {{疾病名: $disease_name}})"
                    # 2. 构建SET语句（设置所有非空属性）
                    set_clauses = []
                    for key, val in props.items():
                        if key != "疾病名":  # 疾病名已用于匹配，无需重复SET
                            set_clauses.append(f"n.{key} = ${key}")
                    set_str = "SET " + ", ".join(set_clauses) if set_clauses else ""
                    
                    # 3. 最终Cypher语句
                    cypher = f"MERGE {match_str} {set_str} RETURN n"
                    
                    # 4. 构建参数字典
                    params = {
                        "disease_name": node_name,
                        **props  # 展开所有属性
                    }
                    
                    # 执行Cypher
                    if self.execute(cypher, params):
                        node_count += 1
            
            print(f"\n✅ 已成功导入{node_count}个疾病节点（仅CSV中存在的内容）")
            return node_count
        except FileNotFoundError:
            print(f"❌ 找不到CSV文件：{csv_path}，请检查文件路径是否正确")
            return 0
        except Exception as e:
            print(f"❌ 导入节点失败：{str(e)}")
            return 0
    
    def create_relationships_from_csv(self):
        """仅基于CSV疾病节点的属性，创建内部关联关系（修复ResultConsumedError）"""
        rel_count = 0
        
        # 1. 拆分临床症状为独立症状节点，并建立"表现为"关系
        print("\n📥 基于CSV临床症状创建关系...")
        # 先获取所有带临床症状的疾病（已转成list，避免结果被消费）
        disease_symptoms = self.execute("""
            MATCH (d:疾病) 
            WHERE d.临床症状 IS NOT NULL AND d.临床症状 <> ''
            RETURN d.疾病名, d.临床症状
        """)
        # 遍历结果（已提前提取为list，无消费问题）
        for record in disease_symptoms:
            disease_name = record["d.疾病名"]
            symptoms_str = record["d.临床症状"]
            # 拆分症状（按"、"分割）
            symptoms = [s.strip() for s in symptoms_str.split("、") if s.strip()]
            for symptom in symptoms:
                if not symptom:
                    continue
                # 创建症状节点
                self.execute("MERGE (s:症状 {症状名: $symptom})", {"symptom": symptom})
                # 建立疾病-症状关系
                self.execute("""
                    MATCH (d:疾病 {疾病名: $disease}), (s:症状 {症状名: $symptom})
                    MERGE (d)-[r:表现为]->(s)
                """, {"disease": disease_name, "symptom": symptom})
                rel_count += 1
        
        # 2. 拆分高危因素为独立节点，建立"存在高危因素"关系
        print("\n📥 基于CSV高危因素创建关系...")
        disease_risks = self.execute("""
            MATCH (d:疾病) 
            WHERE d.高危因素 IS NOT NULL AND d.高危因素 <> ''
            RETURN d.疾病名, d.高危因素
        """)
        for record in disease_risks:
            disease_name = record["d.疾病名"]
            risks_str = record["d.高危因素"]
            risks = [r.strip() for r in risks_str.split("、") if r.strip()]
            for risk in risks:
                if not risk:
                    continue
                self.execute("MERGE (r:高危因素 {名称: $risk})", {"risk": risk})
                self.execute("""
                    MATCH (d:疾病 {疾病名: $disease}), (r:高危因素 {名称: $risk})
                    MERGE (d)-[rel:存在高危因素]->(r)
                """, {"disease": disease_name, "risk": risk})
                rel_count += 1
        
        # 3. 拆分多发群体为独立节点，建立"多发于"关系
        print("\n📥 基于CSV多发群体创建关系...")
        disease_groups = self.execute("""
            MATCH (d:疾病) 
            WHERE d.多发群体 IS NOT NULL AND d.多发群体 <> ''
            RETURN d.疾病名, d.多发群体
        """)
        for record in disease_groups:
            disease_name = record["d.疾病名"]
            groups_str = record["d.多发群体"]
            groups = [g.strip() for g in groups_str.split("、") if g.strip()]
            for group in groups:
                if not group:
                    continue
                self.execute("MERGE (g:多发群体 {名称: $group})", {"group": group})
                self.execute("""
                    MATCH (d:疾病 {疾病名: $disease}), (g:多发群体 {名称: $group})
                    MERGE (d)-[rel:多发于]->(g)
                """, {"disease": disease_name, "group": group})
                rel_count += 1
        
        print(f"\n✅ 已创建{rel_count}个关系（均来自CSV疾病属性拆分，无额外内容）")
        return rel_count
    
    def show_final_stats(self):
        """显示最终数据统计（仅CSV相关内容）"""
        print("\n" + "="*50)
        print("📊 最终数据统计（仅CSV中存在的内容）：")
        print("="*50)
        
        # 查询各类节点数（均转成list避免消费问题）
        total_nodes = self.execute("MATCH (n) RETURN COUNT(n) AS cnt")
        total_nodes = total_nodes[0]["cnt"] if total_nodes else 0
        
        disease_nodes = self.execute("MATCH (n:疾病) RETURN COUNT(n) AS cnt")
        disease_nodes = disease_nodes[0]["cnt"] if disease_nodes else 0
        
        symptom_nodes = self.execute("MATCH (n:症状) RETURN COUNT(n) AS cnt")
        symptom_nodes = symptom_nodes[0]["cnt"] if symptom_nodes else 0
        
        risk_nodes = self.execute("MATCH (n:高危因素) RETURN COUNT(n) AS cnt")
        risk_nodes = risk_nodes[0]["cnt"] if risk_nodes else 0
        
        group_nodes = self.execute("MATCH (n:多发群体) RETURN COUNT(n) AS cnt")
        group_nodes = group_nodes[0]["cnt"] if group_nodes else 0
        
        # 查询总关系数
        total_rels = self.execute("MATCH ()-[r]->() RETURN COUNT(r) AS cnt")
        total_rels = total_rels[0]["cnt"] if total_rels else 0
        
        # 打印统计结果
        print(f"   总节点数：{total_nodes}")
        print(f"   ├─ 疾病节点：{disease_nodes}（CSV直接导入）")
        print(f"   ├─ 症状节点：{symptom_nodes}（CSV临床症状拆分）")
        print(f"   ├─ 高危因素节点：{risk_nodes}（CSV高危因素拆分）")
        print(f"   └─ 多发群体节点：{group_nodes}（CSV多发群体拆分）")
        print(f"   总关系数：{total_rels}（均来自CSV属性）")
        print("="*50)

def main():
    # CSV文件路径（确认和你的文件路径一致）
    csv_path = r"D:\毕设\medical_full_data.csv"
    
    # 初始化Neo4j处理器
    handler = Neo4jHandler()
    
    # 1. 确认清空旧数据
    while True:
        confirm = input("\n⚠️ 是否清空旧数据（仅保留CSV内容）？(yes/no)：").strip().lower()
        if confirm in ["yes", "no"]:
            break
        print("⚠️  请输入 yes 或 no！")
    
    if confirm == "yes":
        handler.clear_all()
    
    # 2. 导入CSV中的疾病节点
    node_count = handler.import_nodes_from_csv(csv_path)
    if node_count == 0:
        print("❌ 无疾病节点导入，程序退出")
        handler.close()
        return
    
    # 3. 基于CSV属性创建关系
    handler.create_relationships_from_csv()
    
    # 4. 显示最终统计
    handler.show_final_stats()
    
    # 5. 关闭连接
    handler.close()
    print("\n🎉 所有数据导入完成！所有内容均来自CSV，无任何额外添加！")

if __name__ == "__main__":
    main()