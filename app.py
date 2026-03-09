# -*- coding: utf-8 -*-
"""
医疗知识问答系统 - 智能推理+图谱可视化版本
核心：症状查疾病、疾病查关联、图谱数据展示
"""
from flask import Flask, request, jsonify, render_template
from neo4j import GraphDatabase, basic_auth

app = Flask(__name__)

# Neo4j连接（保持不变）
class Neo4jDB:
    def __init__(self):
        self.driver = GraphDatabase.driver(
            uri="bolt://localhost:7687",
            auth=basic_auth("neo4j", "12345678"),
            database="neo4j"
        )
    
    def execute_query(self, cypher, params=None):
        try:
            with self.driver.session() as session:
                result = session.run(cypher, params or {})
                return [dict(record) for record in result]
        except Exception as e:
            print(f"❌ Neo4j查询失败：{str(e)}")
            return []
    
    def close(self):
        if self.driver:
            self.driver.close()

db = Neo4jDB()

# 首页（新增图谱可视化页面）
@app.route('/')
def index():
    return render_template('index.html')

# ========== 升级1：智能推理API（症状查疾病） ==========
@app.route('/api/infer/disease_by_symptom', methods=['POST'])
def disease_by_symptom():
    """根据症状推理可能的疾病（Neo4j核心优势）"""
    try:
        data = request.get_json()
        symptom = data.get('symptom', '').strip().replace('　', '').replace(' ', '')
        if not symptom:
            return jsonify({'code':400, 'msg':'请输入症状（如：鼻塞、头痛）', 'data':{}})
        
        # Cypher核心：反向查询（症状→疾病），按匹配度排序
        cypher = """
        MATCH (s:症状 {症状名: $symptom})<-[:表现为]-(d:疾病)
        OPTIONAL MATCH (d)-[:存在高危因素]->(r:高危因素)
        OPTIONAL MATCH (d)-[:多发于]->(g:多发群体)
        RETURN 
            d.疾病名 AS 疾病名称,
            d.简介 AS 疾病简介,
            collect(DISTINCT r.名称) AS 高危因素,
            collect(DISTINCT g.名称) AS 多发群体,
            count(s) AS 匹配度
        ORDER BY 匹配度 DESC
        LIMIT 10
        """
        
        results = db.execute_query(cypher, {"symptom": symptom})
        # 格式处理
        for res in results:
            for key in res:
                if res[key] is None:
                    res[key] = "无"
                elif isinstance(res[key], list):
                    res[key] = "、".join(res[key]) if res[key] else "无"
        
        return jsonify({
            'code':200,
            'msg': f'根据「{symptom}」查询到{len(results)}种可能的疾病',
            'data': results
        })
    except Exception as e:
        return jsonify({'code':500, 'msg':f'推理失败：{str(e)}', 'data':{}})

# ========== 升级2：图谱数据API（获取疾病关联的所有实体和关系） ==========
@app.route('/api/graph/get_disease_relations', methods=['POST'])
def get_disease_relations():
    """获取疾病的关联图谱数据（用于可视化）"""
    try:
        data = request.get_json()
        disease_name = data.get('disease', '').strip().replace('　', '').replace(' ', '')
        if not disease_name:
            return jsonify({'code':400, 'msg':'请输入疾病名称', 'data':{}})
        
        # Cypher核心：查询疾病的所有关联实体和关系
        cypher = """
        // 主节点：疾病
        MATCH (d:疾病 {疾病名: $disease})
        // 关联节点：症状、高危因素、多发群体
        OPTIONAL MATCH (d)-[r1:表现为]->(s:症状)
        OPTIONAL MATCH (d)-[r2:存在高危因素]->(risk:高危因素)
        OPTIONAL MATCH (d)-[r3:多发于]->(g:多发群体)
        
        // 构建节点和关系数据（适配ECharts图谱格式）
        RETURN 
            // 主节点
            {id: d.疾病名, name: d.疾病名, category: 0} AS main_node,
            // 症状节点
            collect(DISTINCT {id: s.症状名, name: s.症状名, category: 1}) AS symptom_nodes,
            // 高危因素节点
            collect(DISTINCT {id: risk.名称, name: risk.名称, category: 2}) AS risk_nodes,
            // 多发群体节点
            collect(DISTINCT {id: g.名称, name: g.名称, category: 3}) AS group_nodes,
            // 关系
            collect(DISTINCT {source: d.疾病名, target: s.症状名, relationship: '表现为'}) AS symptom_rels,
            collect(DISTINCT {source: d.疾病名, target: risk.名称, relationship: '存在高危因素'}) AS risk_rels,
            collect(DISTINCT {source: d.疾病名, target: g.名称, relationship: '多发于'}) AS group_rels
        LIMIT 1
        """
        
        results = db.execute_query(cypher, {"disease": disease_name})
        if not results:
            return jsonify({'code':200, 'msg':'未查询到该疾病的关联数据', 'data':{}})
        
        result = results[0]
        # 整合所有节点和关系（适配ECharts）
        nodes = [result['main_node']] if result['main_node'] else []
        links = []
        
        # 添加症状节点和关系
        if result['symptom_nodes'] and result['symptom_nodes'][0]['id']:
            nodes.extend(result['symptom_nodes'])
            links.extend([r for r in result['symptom_rels'] if r['target']])
        
        # 添加高危因素节点和关系
        if result['risk_nodes'] and result['risk_nodes'][0]['id']:
            nodes.extend(result['risk_nodes'])
            links.extend([r for r in result['risk_rels'] if r['target']])
        
        # 添加多发群体节点和关系
        if result['group_nodes'] and result['group_nodes'][0]['id']:
            nodes.extend(result['group_nodes'])
            links.extend([r for r in result['group_rels'] if r['target']])
        
        # 去重节点（避免重复）
        unique_nodes = []
        node_ids = set()
        for node in nodes:
            if node['id'] not in node_ids and node['id']:
                node_ids.add(node['id'])
                unique_nodes.append(node)
        
        return jsonify({
            'code':200,
            'msg':'图谱数据查询成功',
            'data': {
                'nodes': unique_nodes,
                'links': links,
                'categories': [
                    {'name': '疾病'},
                    {'name': '症状'},
                    {'name': '高危因素'},
                    {'name': '多发群体'}
                ]
            }
        })
    except Exception as e:
        return jsonify({'code':500, 'msg':f'图谱查询失败：{str(e)}', 'data':{}})

# ========== 保留原有疾病详情查询API ==========
@app.route('/api/query/disease_full_details', methods=['POST'])
def disease_full_details():
    try:
        disease_name = request.form.get('disease', '').strip() or request.get_json().get('disease', '').strip()
        disease_name = disease_name.replace('　', '').replace(' ', '')
        if not disease_name:
            return jsonify({'code':400, 'msg':'请输入疾病名称', 'data':{}})
        
        cypher = """
        MATCH (d:疾病 {疾病名: $disease})
        OPTIONAL MATCH (d)-[:表现为]->(s:症状)
        OPTIONAL MATCH (d)-[:存在高危因素]->(r:高危因素)
        OPTIONAL MATCH (d)-[:多发于]->(g:多发群体)
        RETURN 
            d.疾病名 AS 疾病名称,
            d.简介 AS 疾病简介,
            d.常见程度 AS 常见程度,
            d.治疗周期 AS 治疗周期,
            d.多发地区 AS 多发地区,
            d.辅助检查 AS 辅助检查,
            d.发病率 AS 发病率,
            collect(DISTINCT s.症状名) AS 临床症状,
            collect(DISTINCT r.名称) AS 高危因素,
            collect(DISTINCT g.名称) AS 多发群体
        LIMIT 1
        """
        
        results = db.execute_query(cypher, {"disease": disease_name})
        if results:
            result = results[0]
            for key in result:
                if result[key] is None:
                    result[key] = "无"
                elif isinstance(result[key], list):
                    result[key] = "、".join(result[key]) if result[key] else "无"
            return jsonify({'code':200, 'msg':'查询成功', 'data':result})
        else:
            return jsonify({'code':200, 'msg':f'未查询到「{disease_name}」', 'data':{}})
    except Exception as e:
        return jsonify({'code':500, 'msg':f'查询失败：{str(e)}', 'data':{}})

# 启动服务
if __name__ == '__main__':
    test_count = db.execute_query("MATCH (d:疾病) RETURN COUNT(d) AS cnt LIMIT 1")
    print(f"✅ 疾病节点数：{test_count[0]['cnt'] if test_count else 0}")
    app.run(debug=True, host='0.0.0.0', port=5000)