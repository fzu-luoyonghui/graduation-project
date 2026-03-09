# ===================== 1. 基础导入（保留原始可运行逻辑） =====================
import os
import re
import json
import pandas as pd
from flask import Flask, request, jsonify, render_template,session
from flask_cors import CORS
from flask_session import Session
from dotenv import load_dotenv
from openai import OpenAI
from neo4j import GraphDatabase, basic_auth

# ===================== 2. 环境配置 =====================
load_dotenv(dotenv_path="D:\\毕设\\.env")  # 手动指定.env绝对路径
app = Flask(__name__)
CORS(app, resources=r'/*')

# 多轮对话-SESSION配置
app.secret_key = "medical_qa_2026_bishe"
app.config['SESSION_TYPE'] = 'filesystem'
app.config['PERMANENT_SESSION_LIFETIME'] = 3600
Session(app)

# Neo4j连接（改这里！）
class Neo4jDB:
    def __init__(self):
        self.driver = GraphDatabase.driver(
            uri="bolt://localhost:7687",
            auth=basic_auth("neo4j", "12345678"),  # 你的Neo4j密码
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
neo4j_db = Neo4jDB()

# 豆包API配置（保留原始可运行的OpenAI方式）
client = OpenAI(
    api_key=os.getenv("DOUBAO_API_KEY"),
    base_url=os.getenv("DOUBAO_BASE_URL")
)
# 保留原始的代理配置（能成功访问）
##os.environ["HTTP_PROXY"] = "http://127.0.0.1:7890"
##os.environ["HTTPS_PROXY"] = "http://127.0.0.1:7890"

# ===================== 3. CSV加载（保留原始可运行逻辑） =====================
csv_path = "D:\\毕设\\medical_full_data.csv"  # 你的CSV路径
medical_data = {}
all_attrs = []
all_node_names = []

def load_medical_data():
    global medical_data, all_attrs, all_node_names
    try:
        df = pd.read_csv(csv_path, encoding="utf-8").fillna("")
        medical_dict = {}
        
        for idx, row in df.iterrows():
            node_type = row["节点类型"].strip()
            node_name = row["节点名称"].strip()
            
            if node_type not in medical_dict:
                medical_dict[node_type] = {}
            if node_name not in medical_dict[node_type]:
                medical_dict[node_type][node_name] = {}
            
            # 保留原始的属性加载逻辑
            for i in range(1, 10):
                attr_key_col = f"属性{i}"
                attr_val_col = f"属性值{i}"
                
                if attr_key_col not in df.columns or attr_val_col not in df.columns:
                    continue
                
                attr_key = row[attr_key_col].strip()
                attr_val = row[attr_val_col].strip()
                
                if attr_key and attr_val:
                    medical_dict[node_type][node_name][attr_key] = attr_val
        
        # 提取所有属性和节点名
        all_attrs = []
        all_node_names = []
        for node_type in medical_dict.values():
            all_node_names.extend(node_type.keys())
            for node_name in node_type.values():
                all_attrs.extend(node_name.keys())
        all_attrs = list(set(all_attrs))
        all_node_names = list(set(all_node_names))
        
        medical_data = medical_dict
        print(f"✅ 成功加载{len(medical_data)}类医疗数据")
        print(f"✅ 支持的属性：{all_attrs}")
        print(f"✅ 支持的节点：{all_node_names}")
    except Exception as e:
        print(f"❌ 加载CSV失败：{e}")

load_medical_data()

# ===================== 4. 意图解析（保留原始可运行逻辑） =====================
def parse_intent(user_query):
    system_prompt = f"""
    你是医疗查询意图解析专家，仅输出JSON字符串，无任何额外内容。
    核心任务：解析用户自然语言问题，自动匹配CSV中的标准实体/属性（支持同义词/口语化表达）。
    规则：
    1. 可用节点类型：{list(medical_data.keys())}；
    2. CSV中的标准节点名：{all_node_names}；
    3. CSV中的标准属性名：{all_attrs}；
    4. 处理同义词：比如“睡眠不足”→“熬夜”，“发烧”→“发热”，“症状”→“临床症状”；
    5. 输出字段：query_type、node_type、node_name（仅node2attr）、attr_key、attr_val（仅attr2node）。
    """
    try:
        response = client.chat.completions.create(
            model=os.getenv("DOUBAO_MODEL"),
            messages=[
                {"role": "system", "content": system_prompt.strip()},
                {"role": "user", "content": user_query.strip()}
            ],
            temperature=0.1
        )
        raw_result = response.choices[0].message.content.strip()
        json_match = re.search(r'\{.*\}', raw_result, re.DOTALL)
        if not json_match:
            return None
        intent = json.loads(json_match.group())
        return intent
    except Exception as e:
        print(f"解析意图失败：{e}")
        return None

# ===================== 5. LLM语义匹配（新增，兼容多跳推理） =====================
def llm_match_intent(user_query):
    """用豆包LLM直接解析意图+匹配实体"""
    disease_list = list(medical_data.get("疾病", {}).keys()) if "疾病" in medical_data else []
    attr_list = all_attrs
    
    system_prompt = f"""
    你是医疗语义匹配专家，仅输出JSON字符串，无任何额外内容，不要加其他解释。
    核心任务：
    1. 从用户问题中提取最相关的3个疾病名（必须从以下列表选：{disease_list}）；
    2. 从用户问题中提取最相关的3个属性名（必须从以下列表选：{attr_list}）；
    3. 判断是否是多跳推理问题（包含"哪些""还会""导致""引发""同时""此外"等关键词则为true，否则false）。
    输出格式严格遵循：
    {{
        "top_diseases": ["疾病1", "疾病2", "疾病3"],
        "top_attrs": ["属性1", "属性2", "属性3"],
        "is_multi_hop": true/false
    }}
    """
    try:
        response = client.chat.completions.create(
            model=os.getenv("DOUBAO_MODEL"),
            messages=[
                {"role": "system", "content": system_prompt.strip()},
                {"role": "user", "content": user_query.strip()}
            ],
            temperature=0.1
        )
        raw_result = response.choices[0].message.content.strip()
        json_match = re.search(r'\{.*\}', raw_result, re.DOTALL)
        if json_match:
            bert_result = json.loads(json_match.group())
        else:
            bert_result = {"top_diseases": [], "top_attrs": [], "is_multi_hop": False}
        return bert_result
    except Exception as e:
        print(f"❌ LLM匹配失败：{e}")
        return {"top_diseases": [], "top_attrs": [], "is_multi_hop": False}

# ===================== 6. 数据查询（保留原始逻辑+新增多跳推理） =====================
def query_data(intent):
    """基础查询函数（保留原始可运行逻辑）"""
    if not intent:
        return None, None, None
    
    query_type = intent.get("query_type")
    node_type = intent.get("node_type")
    attr_key = intent.get("attr_key")

    # 节点查属性
    if query_type == "node2attr":
        node_name = intent.get("node_name")
        if node_type not in medical_data or node_name not in medical_data[node_type]:
            raw_text = f"未查询到「{node_name}」的相关信息"
            return "node2attr", raw_text, None
        node_attrs = medical_data[node_type][node_name]
        if attr_key not in node_attrs:
            raw_text = f"「{node_name}」暂无「{attr_key}」相关信息"
            return "node2attr", raw_text, None
        raw_text = f"{node_name}的{attr_key}：{node_attrs[attr_key]}"
        return "node2attr", raw_text, {
            "node_name": node_name,
            "attr_key": attr_key,
            "attr_val": node_attrs[attr_key]
        }
    
    # 属性查节点
    elif query_type == "attr2node":
        attr_val = intent.get("attr_val")
        result_nodes = []
        if node_type not in medical_data:
            raw_text = f"暂不支持「{node_type}」类型的查询"
            return "attr2node", raw_text, None
        for node_name, node_attrs in medical_data[node_type].items():
            if attr_key in node_attrs and attr_val in node_attrs[attr_key]:
                result_nodes.append(node_name)
        if not result_nodes:
            raw_text = f"未查询到「{attr_key}={attr_val}」相关的{node_type}"
            return "attr2node", raw_text, None
        raw_text = f"「{attr_key}={attr_val}」对应的疾病有：{ '、'.join(result_nodes) }"
        return "attr2node", raw_text, {
            "attr_key": attr_key,
            "attr_val": attr_val,
            "result_nodes": result_nodes
        }
    
    else:
        raw_text = "暂不支持该类型的查询，请换种方式提问"
        return None, raw_text, None

def query_multi_hop(bert_result, user_query):
    """多跳推理核心函数"""
    top_disease = bert_result['top_diseases'][0] if bert_result['top_diseases'] else ""
    if not top_disease or top_disease not in medical_data.get("疾病", {}):
        return f"未查询到「{top_disease}」的相关信息"
    
    disease_attrs = medical_data["疾病"][top_disease]
    hop1_attr = next((k for k in disease_attrs.keys() if any(attr in k for attr in ['高危因素', '症状', '病因'])), "")
    if not hop1_attr:
        return f"{top_disease}无高危因素/症状/病因相关信息"
    
    hop1_vals = disease_attrs[hop1_attr].split('、')
    hop2_diseases = []
    for val in hop1_vals:
        for d, attrs in medical_data["疾病"].items():
            if d == top_disease:
                continue
            for k, v in attrs.items():
                if val in v and d not in hop2_diseases:
                    hop2_diseases.append(d)
    
    if hop2_diseases:
        return f"{top_disease}的{hop1_attr}为：{disease_attrs[hop1_attr]}；这些因素还可能导致{len(hop2_diseases)}种疾病，包括：{('、').join(hop2_diseases[:5])}等。"
    else:
        return f"{top_disease}的{hop1_attr}为：{disease_attrs[hop1_attr]}；暂未查询到这些因素对应的其他疾病。"

# ===================== 7. LLM回答格式化（保留原始逻辑） =====================
def format_answer_with_llm(user_query, raw_text):
    """用大模型把原始格式文字改成自然语言"""
    system_prompt = """
    你是医疗科普专家，需要把原始查询结果改成自然、流畅、口语化的回答。
    规则：
    1. 回答要简洁明了，符合日常交流语气，不要使用「XX=XX」这种固定格式；
    2. 属性查节点（比如“熬夜是哪些病的高危因素？”）：用“XX容易导致XX、XX等病症”或“长期XX可能引发XX、XX”；
    3. 节点查属性（比如“普通感冒的治疗周期？”）：用“XX的XX为XX”或“XX通常需要XX”；
    4. 严格基于原始数据，不添加额外信息，保持回答简短。
    """
    try:
        response = client.chat.completions.create(
            model=os.getenv("DOUBAO_MODEL"),
            messages=[
                {"role": "system", "content": system_prompt.strip()},
                {"role": "user", "content": f"用户问题：{user_query}\n原始数据：{raw_text}"}
            ],
            temperature=0.3
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        print(f"大模型组织回答失败：{e}")
        return raw_text

# ===================== 8. API接口（融合原始逻辑+多轮对话） =====================
@app.route('/api/medical_qa', methods=['POST'])
def medical_qa_api():
    """核心问答接口（加详细日志+兜底）"""
    try:
        # 1. 打印请求数据，排查参数问题
        request_data = request.get_json()
        print(f"📩 收到请求：{request_data}")
        
        user_query = request_data.get("query", "").strip()
        if not user_query:
            return jsonify({
                "code": 0,
                "answer": "请输入有效的医疗问题！",
                "raw_text": "",
                "history": []
            })
        
        # 2. 多轮对话上下文
        if 'chat_history' not in session:
            session['chat_history'] = []
        if 'current_disease' not in session:
            session['current_disease'] = ""
        chat_history = session['chat_history']
        current_disease = session['current_disease']
        
        # 3. 识别追问
        follow_up_keys = ['它', '这个', '该疾病', '该病', '还有', '其他', '另外']
        is_follow_up = any(key in user_query for key in follow_up_keys)
        full_query = f"{current_disease}，{user_query}" if (is_follow_up and current_disease) else user_query
        print(f"🔍 处理后的查询：{full_query}")
        
        # 4. 先尝试多跳推理（加异常捕获）
        try:
            bert_result = llm_match_intent(full_query)
            print(f"🤖 多跳推理结果：{bert_result}")
            if bert_result.get("is_multi_hop"):
                multi_answer = query_multi_hop(bert_result, full_query)
                chat_history.append({'query': user_query, 'answer': multi_answer, 'disease': bert_result['top_diseases'][0] if bert_result['top_diseases'] else ""})
                if len(chat_history) > 5:
                    chat_history.pop(0)
                session['chat_history'] = chat_history
                session['current_disease'] = bert_result['top_diseases'][0] if bert_result['top_diseases'] else ""
                return jsonify({
                    "code": 1,
                    "answer": multi_answer,
                    "raw_text": multi_answer,
                    "history": chat_history,
                    "current_disease": session['current_disease']
                })
        except Exception as e:
            print(f"⚠️ 多跳推理失败，降级到基础查询：{e}")
        
        # 5. 基础查询（原始可运行逻辑）
        intent = parse_intent(full_query)
        print(f"🧠 意图解析结果：{intent}")
        if not intent:
            return jsonify({
                "code": 0,
                "answer": "无法理解你的查询意图，请换一种问法！",
                "raw_text": "",
                "history": chat_history
            })
        
        query_type, raw_text, result_data = query_data(intent)
        print(f"📊 数据查询结果：类型={query_type}, 原始文本={raw_text}")
        if not query_type:
            return jsonify({
                "code": 0,
                "answer": raw_text,
                "raw_text": "",
                "history": chat_history
            })
        
        # 6. LLM格式化回答
        final_answer = format_answer_with_llm(full_query, raw_text)
        print(f"💬 最终回答：{final_answer}")
        
        # 7. 更新会话
        new_disease = intent.get("node_name") if intent.get("node_type") == "疾病" else current_disease
        if new_disease and not is_follow_up:
            session['current_disease'] = new_disease
        chat_history.append({'query': user_query, 'answer': final_answer, 'disease': session['current_disease']})
        if len(chat_history) > 5:
            chat_history.pop(0)
        session['chat_history'] = chat_history
        
        return jsonify({
            "code": 1,
            "answer": final_answer,
            "raw_text": raw_text,
            "history": chat_history,
            "current_disease": session['current_disease']
        })
    
    # 8. 捕获所有异常，打印详细日志（关键！）
    except Exception as e:
        import traceback
        error_detail = traceback.format_exc()  # 打印完整堆栈
        print(f"❌ API接口异常：{error_detail}")
        return jsonify({
            "code": 0,
            "answer": f"服务器内部错误：{str(e)}",  # 显示具体错误，方便排查
            "raw_text": "",
            "history": session.get('chat_history', [])
        })
# ===================== 9. Neo4j相关接口（保留） =====================
@app.route('/api/graph/get_disease_relations', methods=['POST'])
def get_disease_relations():
    """图谱可视化接口"""
    try:
        data = request.get_json()
        disease_name = data.get('disease', '').strip().replace('　', '').replace(' ', '')
        if not disease_name:
            return jsonify({'code':0, 'msg':'请输入疾病名称', 'data':{}})
        
        cypher = """
        MATCH (d:疾病 {疾病名: $disease})
        OPTIONAL MATCH (d)-[r1:表现为]->(s:症状)
        OPTIONAL MATCH (d)-[r2:存在高危因素]->(risk:高危因素)
        OPTIONAL MATCH (d)-[r3:多发于]->(g:多发群体)
        RETURN 
            {id: d.疾病名, name: d.疾病名, category: 0} AS main_node,
            collect(DISTINCT {id: s.症状名, name: s.症状名, category: 1}) AS symptom_nodes,
            collect(DISTINCT {id: risk.名称, name: risk.名称, category: 2}) AS risk_nodes,
            collect(DISTINCT {id: g.名称, name: g.名称, category: 3}) AS group_nodes,
            collect(DISTINCT {source: d.疾病名, target: s.症状名, label: '表现为'}) AS symptom_rels,
            collect(DISTINCT {source: d.疾病名, target: risk.名称, label: '存在高危因素'}) AS risk_rels,
            collect(DISTINCT {source: d.疾病名, target: g.名称, label: '多发于'}) AS group_rels
        LIMIT 1
        """
        results = neo4j_db.execute_query(cypher, {"disease": disease_name})
        if not results:
            return jsonify({'code':1, 'msg':'未查询到该疾病的关联数据', 'data':{}})
        
        result = results[0]
        nodes = [result['main_node']] if result['main_node'] else []
        links = []
        if result['symptom_nodes'] and result['symptom_nodes'][0]['id']:
            nodes.extend(result['symptom_nodes'])
            links.extend([r for r in result['symptom_rels'] if r['target']])
        if result['risk_nodes'] and result['risk_nodes'][0]['id']:
            nodes.extend(result['risk_nodes'])
            links.extend([r for r in result['risk_rels'] if r['target']])
        if result['group_nodes'] and result['group_nodes'][0]['id']:
            nodes.extend(result['group_nodes'])
            links.extend([r for r in result['group_rels'] if r['target']])
        
        # 节点去重
        unique_nodes = []
        node_ids = set()
        for node in nodes:
            if node['id'] not in node_ids and node['id']:
                node_ids.add(node['id'])
                unique_nodes.append(node)
        
        return jsonify({
            'code':1,
            'msg':'图谱数据查询成功',
            'data': {
                'nodes': unique_nodes,
                'links': links,
                'categories': [{"name": "疾病"},{"name": "症状"},{"name": "高危因素"},{"name": "多发群体"}]
            }
        })
    except Exception as e:
        print(f"图谱接口错误：{e}")
        return jsonify({'code':0, 'msg':f'图谱查询失败：{str(e)}', 'data':{}})

@app.route('/api/infer/disease_by_symptom', methods=['POST'])
def disease_by_symptom():
    """症状查疾病接口"""
    try:
        data = request.get_json()
        symptom = data.get('symptom', '').strip().replace('　', '').replace(' ', '')
        if not symptom:
            return jsonify({'code':0, 'msg':'请输入症状（如：鼻塞、头痛）', 'data':{}})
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
        results = neo4j_db.execute_query(cypher, {"symptom": symptom})
        for res in results:
            for key in res:
                if res[key] is None:
                    res[key] = "无"
                elif isinstance(res[key], list):
                    res[key] = "、".join(res[key]) if res[key] else "无"
        return jsonify({
            'code':1,
            'msg': f'根据「{symptom}」查询到{len(results)}种可能的疾病',
            'data': results
        })
    except Exception as e:
        print(f"症状查疾病接口错误：{e}")
        return jsonify({'code':0, 'msg':f'推理失败：{str(e)}', 'data':{}})

# ===================== 10. 首页路由（改回原始的templates目录） =====================
@app.route('/')
def index():
    """返回前端页面（改回原始的templates目录）"""
    return render_template('index.html')

# ===================== 11. 启动服务 =====================
if __name__ == '__main__':
    if not os.path.exists(csv_path):
        print(f"❌ 未找到CSV文件：{csv_path}")
    else:
        print("✅ 服务启动成功，访问 http://127.0.0.1:5000")
        app.run(host='0.0.0.0', port=5000, debug=True)