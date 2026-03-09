"""
清除Neo4j医疗知识图谱遗留数据
文件名: clear_medical_data.py
功能: 安全删除医疗相关节点和关系，保留其他数据
"""
from neo4j_core import Neo4jMedicalHandler

def clear_medical_nodes_and_rels():
    """清除医疗相关节点（疾病/症状/药物/科室/医生）及关联关系"""
    print("🔍 开始清除医疗知识图谱遗留数据...")
    
    # 初始化数据库连接
    with Neo4jMedicalHandler() as db:
        # 先获取清除前的统计
        before_stats = db.get_medical_stats()
        print(f"\n清除前统计：")
        print(f"   总节点数：{before_stats['总节点数']}")
        print(f"   医疗节点数：{before_stats['疾病数'] + before_stats['症状数'] + before_stats['药物数'] + before_stats['科室数'] + before_stats['医生数']}")
        
        # 定义医疗节点标签列表
        medical_labels = ["疾病", "症状", "药物", "科室", "医生"]
        
        # 逐个删除医疗节点（会自动删除关联关系）
        deleted_count = 0
        for label in medical_labels:
            # MATCH + DELETE 组合删除指定标签的节点
            cypher = f"MATCH (n:{label}) DETACH DELETE n"
            if db.execute_write(cypher):
                # 查询删除数量
                count_res = db.execute_query(f"MATCH (n:{label}) RETURN COUNT(n) AS cnt")
                deleted = before_stats[f"{label}数"] - (count_res[0]['cnt'] if count_res else 0)
                deleted_count += deleted
                print(f"   ✅ 已删除{label}节点：{deleted}个")
        
        # 获取清除后的统计
        after_stats = db.get_medical_stats()
        print(f"\n清除后统计：")
        print(f"   总节点数：{after_stats['总节点数']}")
        print(f"   剩余医疗节点数：{after_stats['疾病数'] + after_stats['症状数'] + after_stats['药物数'] + after_stats['科室数'] + after_stats['医生数']}")
        
        print(f"\n🎉 清除完成！共删除医疗相关节点：{deleted_count}个")

if __name__ == "__main__":
    # 二次确认（防止误操作）
    confirm = input("⚠️  确认要清除医疗知识图谱数据吗？(输入 yes 确认)：").strip()
    if confirm.lower() == "yes":
        clear_medical_nodes_and_rels()
    else:
        print("❌ 操作已取消")