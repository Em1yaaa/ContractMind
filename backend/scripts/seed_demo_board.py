# -*- coding: utf-8 -*-
"""为答辩演示灌入一批"看起来像真实运营"的合同数据。

只写入 ``stored_filename`` 以 ``seeded-`` 开头的合同，可随时用 ``--clean`` 整体删除，
不会碰真实样本（demo_data 里那批）和已有记录。

用法（在 backend 目录）：
    ..\\.venv\\Scripts\\python.exe -m scripts.seed_demo_board --dry-run
    ..\\.venv\\Scripts\\python.exe -m scripts.seed_demo_board --count 180
    ..\\.venv\\Scripts\\python.exe -m scripts.seed_demo_board --clean
"""

from __future__ import annotations

import argparse
import hashlib
import math
import random
import re
from datetime import datetime, timedelta

from sqlalchemy import delete, func, select

from app.core.database import SessionLocal
from app.models import (
    Contract,
    ContractReview,
    ContractVersion,
    Notification,
    RiskFinding,
    User,
)
from app.models.entities import utcnow

TAG = "seeded-"
SEED = 20261119

# --------------------------------------------------------------------------
# 风险库：与 app/risk_engine/taxonomy.py 的标准名保持一致
# --------------------------------------------------------------------------
# (code, 标准名, 等级, 分类, 条款样例, 命中片段, 判定理由, 潜在影响, 修改建议, 建议条款)
RISK_LIBRARY = [
    (
        "UNLIMITED_LIABILITY", "无限责任", "HIGH", "责任",
        "第4条 违约责任。乙方因履行本合同给甲方造成的一切损失，包括但不限于直接损失、间接损失、"
        "可得利益损失、商誉损失及第三方索赔，均由乙方承担全部赔偿责任，赔偿金额不设上限。",
        "赔偿金额不设上限",
        "条款约定乙方对一切损失承担全部赔偿责任且未设金额上限，属于无上限责任承担，"
        "与企业标准中“赔偿责任以合同总价为限”的要求不一致。",
        "一旦发生争议，赔偿范围可能远超合同金额，且间接损失与商誉损失难以预估，"
        "将直接冲击年度预算与利润。",
        "将赔偿范围限定为直接损失，并以合同总价款（或已支付价款）作为赔偿上限；"
        "间接损失、可得利益损失原则上排除，故意或重大过失情形可另行约定。",
        "除故意或重大过失外，任何一方就本合同承担的累计赔偿责任总额不超过合同总价款的100%，"
        "且不包括间接损失、可得利益损失及商誉损失。",
    ),
    (
        "LONG_PAYMENT_TERM", "付款周期过长", "MEDIUM", "付款",
        "第2条 价款与支付。甲方应于收到乙方开具的增值税专用发票并经内部审批通过后180日内，"
        "以银行转账方式支付合同价款。",
        "180日内",
        "约定的付款账期为180天，超过企业标准账期90天上限，且未约定逾期付款的违约责任。",
        "按合同金额测算，账期每延长30天约增加资金占用成本，全年累计占用规模较大，"
        "同时削弱对供应商的议价能力。",
        "将付款期限压缩至验收合格并收到合规发票后30日内，最长不超过60日；"
        "同时补充逾期付款按日计息的违约责任条款。",
        "甲方应于验收合格并收到乙方开具的合规发票后30日内支付合同价款；"
        "逾期支付的，按未付金额每日万分之五支付逾期利息。",
    ),
    (
        "EXCESSIVE_LIQUIDATED_DAMAGES", "固定违约金比例过高", "HIGH", "违约",
        "第4条 违约责任。乙方逾期交付或交付不符合约定的，应按合同总价款的50%向甲方支付违约金，"
        "并另行赔偿甲方因此产生的全部损失。",
        "按合同总价款的50%向甲方支付违约金",
        "固定违约金比例为合同总价款的50%，显著高于企业标准中10%—20%的区间，"
        "且未与实际损失挂钩，存在被认定为过分高于损失而调整的空间。",
        "违约金与实际损失脱钩，一旦触发将造成对方严重违约成本，可能在履约中被要求对等适用，"
        "同时增加条款被司法调整的不确定性。",
        "将违约金比例调整为合同总价款的5%—15%，并约定以实际损失为基准、"
        "设置违约金与损失赔偿不重复计算的处理规则。",
        "乙方逾期交付的，每逾期一日按合同总价款的0.5‰支付违约金，累计不超过合同总价款的10%；"
        "违约金不足以弥补实际损失的，就差额部分另行赔偿。",
    ),
    (
        "UNILATERAL_TERMINATION", "单方解除权缺少合理边界", "HIGH", "解除",
        "第5条 合同解除。甲方有权根据业务需要随时解除本合同，无需说明理由，"
        "亦无需承担任何违约责任，乙方应无条件配合。",
        "随时解除本合同，无需说明理由",
        "甲方享有无条件的任意解除权，且明确排除违约责任，属于单方权利显著扩张，"
        "不符合企业标准中“解除权应限定于根本违约等法定或约定情形”的要求。",
        "乙方已投入的人力、备货与产能可能无法收回，若对方主张对等权利，"
        "我方在项目中途被解除时将缺乏救济手段。",
        "将解除权限定于对方根本违约、不可抗力持续超过约定期间等情形，"
        "并约定解除前的书面催告程序与已完成部分的结算方式。",
        "一方严重违反本合同且在收到书面催告后15日内未纠正的，另一方有权解除合同；"
        "合同解除不影响已完成部分的结算与违约责任的主张。",
    ),
    (
        "OVERBROAD_IP_OWNERSHIP", "知识产权归属范围过宽", "HIGH", "知识产权",
        "第7条 知识产权。基于本合同产生的全部知识产权，包括但不限于背景技术、"
        "既有成果、衍生成果及相关文档，均归甲方单独所有，乙方不得自行使用或授权第三方使用。",
        "包括但不限于背景技术、既有成果",
        "条款将乙方背景知识产权与既有成果一并纳入归属范围，超出企业标准中"
        "“仅履约新增成果归委托方”的约定，范围过宽。",
        "乙方可能因此失去既有技术资产的使用权，影响后续项目复用；"
        "若我方为成果使用方，也可能因权利瑕疵导致技术落地受阻。",
        "区分背景知识产权与履约新增成果：背景知识产权仍归原权利人，"
        "履约新增成果按约定归属，并为对方设定必要的使用许可。",
        "双方各自拥有的背景知识产权不因本合同发生转移；履约过程中新增的成果归甲方所有，"
        "乙方保留在不泄露甲方商业秘密前提下的通用技术复用权利。",
    ),
    (
        "OVERBROAD_CONFIDENTIALITY", "保密范围、期限与例外边界过宽", "MEDIUM", "保密",
        "第8条 保密义务。乙方对甲方提供的一切信息负有永久保密义务，"
        "未经甲方书面同意不得向任何第三方披露，该义务不因合同终止而失效。",
        "一切信息负有永久保密义务",
        "保密范围覆盖“一切信息”且期限为永久，未设置已公开信息、独立开发、"
        "法定披露等例外情形，超出企业标准要求。",
        "过于宽泛的保密义务在履约中难以执行，且可能限制乙方对通用技术的正常使用，"
        "一旦发生争议易被主张违约。",
        "将保密信息限定为标注或书面确认为保密的材料，保密期限约定为合同终止后3—5年，"
        "并补充已公开、独立开发、依法披露等例外。",
        "本条约定的保密信息指一方以书面方式标注为保密的信息，保密期限为合同终止后3年；"
        "已进入公有领域、接收方独立开发或依法律强制披露的信息不属于保密信息。",
    ),
    (
        "SUBJECTIVE_ACCEPTANCE", "验收标准由甲方主观决定", "MEDIUM", "验收",
        "第3条 交付与验收。乙方交付后由甲方组织验收，验收是否合格以甲方书面确认意见为准，"
        "甲方认为不符合要求的，乙方应无条件整改直至甲方满意。",
        "以甲方书面确认意见为准",
        "验收标准未量化，以甲方主观确认为准且未约定验收期限，"
        "不符合企业标准中“验收标准应客观可验证”的要求。",
        "验收环节缺乏客观依据，可能导致反复整改、交付延期，"
        "并影响付款起算时点与项目整体进度。",
        "约定可量化的验收指标、验收期限与逾期未反馈视为通过的规则，"
        "并明确整改次数上限与二次验收程序。",
        "乙方交付后5个工作日内，甲方应按附件《验收标准》组织验收并出具书面意见；"
        "逾期未出具意见的视为验收合格；需整改的，乙方应在10个工作日内完成，"
        "同一问题整改不超过两次。",
    ),
    (
        "ASYMMETRIC_LIABILITY", "双方赔偿责任不对等", "HIGH", "责任",
        "第4条 违约责任。乙方违反本合同任何约定的，应赔偿甲方全部损失；"
        "甲方违反本合同约定的，仅在其存在故意或重大过失时承担赔偿责任。",
        "仅在其存在故意或重大过失时承担赔偿责任",
        "违约责任对双方的归责标准明显不对等，甲方责任被限缩至故意或重大过失，"
        "不符合企业标准中“双方责任对等”的要求。",
        "我方作为乙方时将承担几乎全部履约风险，出现争议时难以主张对等赔偿，"
        "影响合同整体的风险收益平衡。",
        "删除单方责任限缩表述，统一双方的归责标准与赔偿范围，"
        "确责任承担与过错程度相匹配。",
        "任何一方违反本合同约定，均应就由此给对方造成的直接损失承担赔偿责任，"
        "双方责任标准一致。",
    ),
    (
        "UNILATERAL_MODIFICATION", "单方修改权且相对方无异议权", "HIGH", "解除",
        "第6条 合同变更。甲方有权根据实际需要单方调整服务范围、交付时间及价格，"
        "并以书面通知方式送达乙方，乙方应予以配合执行。",
        "单方调整服务范围、交付时间及价格",
        "条款赋予甲方单方变更合同实质性内容的权利，且未约定乙方的异议与协商机制，"
        "与合同法关于变更需协商一致的要求不符。",
        "合同核心要素可被单方变更，成本与工期风险向乙方转移，"
        "在履约中可能形成难以拒绝的追加义务。",
        "将变更机制调整为双方书面协商一致，明确变更对价格、工期的影响测算方式，"
        "并设置乙方提出异议的合理期限。",
        "本合同的任何变更应由双方协商一致并签署书面补充协议；"
        "一方提出变更需求的，另一方应在5个工作日内书面回复，"
        "变更涉及价格或工期的，应同步调整。",
    ),
    (
        "RIGHTS_OBLIGATIONS_IMBALANCE", "整体权利义务失衡", "MEDIUM", "权利义务",
        "第9条 其他约定。本合同项下甲方的义务以本条列明为限，"
        "乙方应履行甲方另行书面提出的与本合同相关的其他合理要求。",
        "乙方应履行甲方另行书面提出的其他合理要求",
        "存在开放式义务条款，乙方义务边界不封闭，与甲方的有限义务形成结构性失衡。",
        "开放式义务可能导致履约范围不断扩张，成本难以预估，"
        "并在验收与结算环节形成争议。",
        "封闭双方义务清单，删除开放式表述；确需新增事项的，另行签署补充协议。",
        "双方的权利义务以本合同及其附件约定为限，任何新增事项应另行签署书面补充协议。",
    ),
    (
        "OVERALL_IMBALANCE", "合同整体失衡", "LOW", "其他",
        "第10条 特别约定。本合同解释权归甲方所有，未尽事宜由甲方另行确定。",
        "本合同解释权归甲方所有",
        "条款将合同解释权单方归于甲方，叠加前述权利义务安排，合同整体权利义务结构失衡。",
        "解释权单方归属将在争议中形成不利推定，削弱我方的抗辩空间。",
        "删除单方解释权条款，约定争议时依据合同文本与法律规定解释，"
        "并同步调整前述不对等条款。",
        "本合同的解释适用中华人民共和国法律，双方对条款理解有分歧的，应协商解决。",
    ),
]

WEIGHTS = {"HIGH": 15, "MEDIUM": 8, "LOW": 3}
# 与 RISK_LIBRARY 顺序对应：无限责任/付款/违约金/解除/知识产权/保密/验收/赔偿不对等/单方修改/失衡/整体失衡
# 目标分布约 高风险 35%、中风险 50%、低风险 15%，环形图不会整片飘红
RISK_PICK_WEIGHTS = [8, 26, 7, 7, 5, 18, 20, 3, 3, 6, 5]

# --------------------------------------------------------------------------
# 合同模板
# --------------------------------------------------------------------------
COMPANIES = [
    "华远智造", "恒锐精密", "嘉合供应链", "云启数据", "海霖建设", "明泰医疗",
    "星辰物流", "中科新材", "博纳咨询", "鸿业装饰", "力创机电", "新源环保",
    "瑞丰食品", "天成软件", "越洋贸易", "启明电子", "正合能源", "晟达物流",
    "锦程包装", "德茂重工",
]
OUR_COMPANY = "本公司"
GOODS = [
    "工业机器人", "数控机床", "伺服电机", "包装材料", "精密轴承", "注塑模具",
    "锂电模组", "光伏组件", "冷链设备", "检测仪器", "自动化产线", "工业相机",
]
PROJECTS = ["智慧园区", "供应链数字化", "智能仓储", "生产执行系统", "客户数据平台", "设备联网"]
POSTS = ["研发工程师", "生产主管", "质量工程师", "销售经理", "财务专员"]

TYPE_TEMPLATES = {
    "PURCHASE": ["{year}年度{goods}采购合同", "{goods}采购合同（第{batch}批）", "{goods}批量采购合同"],
    "SALES": ["{goods}年度销售框架合同", "{goods}销售合同", "{goods}供货合同"],
    "NDA": ["{project}项目保密协议", "{project}合作保密协议", "技术交流保密协议"],
    "OUTSOURCING": ["{project}运维服务外包合同", "{project}业务外包服务合同", "信息系统运维外包合同"],
    "EMPLOYMENT": ["劳动合同（{post}）", "劳动合同（{post}·续签）"],
    "LEASE": ["{project}办公场地租赁合同", "仓库租赁合同", "生产厂房租赁合同"],
    "TECH_SERVICE": ["{project}技术服务合同", "{project}信息安全评估服务合同", "设备维保技术服务合同"],
    "SOFTWARE": ["{project}软件开发合同", "{project}系统定制开发合同", "管理平台开发合同"],
    "COOPERATION": ["{project}战略合作协议", "{project}联合运营合作协议", "渠道合作协议"],
    "LOAN": ["流动资金借款合同", "{amount}万元借款合同", "股东借款合同"],
    "OTHER": ["综合服务协议", "框架合作协议", "委托代理协议"],
}
PARTNER_BY_TYPE = {
    "PURCHASE": ["华远智造有限公司", "恒锐精密股份有限公司", "力创机电有限公司", "德茂重工集团",
                 "锦程包装有限公司", "中科新材股份有限公司", "启明电子有限公司", "晟达物流有限公司"],
    "SALES": ["明泰医疗集团", "瑞丰食品有限公司", "星辰物流股份有限公司", "新源环保有限公司",
              "正合能源集团", "越洋贸易有限公司", "嘉合供应链有限公司", "海霖建设有限公司"],
    "OUTSOURCING": ["云启数据股份有限公司", "天成软件有限公司", "博纳咨询有限公司"],
    "TECH_SERVICE": ["云启数据股份有限公司", "天成软件有限公司", "恒锐精密股份有限公司"],
    "SOFTWARE": ["天成软件有限公司", "云启数据股份有限公司", "启明电子有限公司"],
    "NDA": ["云启数据股份有限公司", "天成软件有限公司", "华远智造有限公司", "博纳咨询有限公司"],
    "LEASE": ["海霖建设有限公司", "鸿业装饰有限公司", "锦程包装有限公司"],
    "COOPERATION": ["嘉合供应链有限公司", "越洋贸易有限公司", "星辰物流股份有限公司", "正合能源集团"],
    "LOAN": ["招商银行武汉分行", "中信银行光谷支行", "长江融资租赁有限公司"],
    "EMPLOYMENT": ["张伟", "李静", "王磊", "陈晨", "刘洋", "赵敏"],
    "OTHER": ["博纳咨询有限公司", "嘉合供应链有限公司", "越洋贸易有限公司"],
}

TYPE_MIX = (
    ["PURCHASE"] * 22 + ["SALES"] * 20 + ["OUTSOURCING"] * 14 + ["NDA"] * 14
    + ["TECH_SERVICE"] * 10 + ["SOFTWARE"] * 7 + ["COOPERATION"] * 5
    + ["LEASE"] * 4 + ["EMPLOYMENT"] * 3 + ["LOAN"] * 2 + ["OTHER"] * 3
)

BUSINESS_MEMO = {
    "PURCHASE": "生产部门新增产线配套采购，对方为年度合格供应商，本次为框架内第二次下单。",
    "SALES": "客户年度集中采购，价格按框架协议执行，账期与返利条款需法务确认。",
    "NDA": "双方就联合投标开展技术交流，需在资料交换前完成保密约定。",
    "OUTSOURCING": "现有运维合同到期，拟由原服务商续签一年并扩展监控范围。",
    "EMPLOYMENT": "新增岗位招聘，标准劳动合同模板，薪酬按岗位职级表执行。",
    "LEASE": "办公场地扩租，租期三年，含免租期与物业费分摊约定。",
    "TECH_SERVICE": "设备进入年度维保周期，需明确响应时限与备件供应责任。",
    "SOFTWARE": "业务系统二期开发，涉及与一期系统的接口改造和数据迁移。",
    "COOPERATION": "与渠道方联合拓展区域市场，需明确客户归属与分成比例。",
    "LOAN": "短期流动资金周转，期限六个月，由集团提供连带责任保证。",
    "OTHER": "综合服务事项，按年度框架协议执行，具体以订单为准。",
}


def build_text(our: str, partner: str, amount: str, chosen: list[dict]) -> str:
    """拼装一份合同的正文；风险条款按实际条号重排，保证 evidence 能在正文里命中。"""
    head = (
        f"{our}与{partner}经友好协商，就双方合作事宜达成如下协议，共同遵守。\n"
        f"第1条 合同标的。{partner}向{our}提供本合同附件所列货物或服务，"
        f"合同总价款为人民币{amount}元（含税）。\n"
    )
    body = []
    for index, item in enumerate(chosen, start=2):
        body.append(re.sub(r"^第\d+条", f"第{index}条", item["clause"]))
    no = len(chosen) + 2
    tail = (
        f"第{no}条 争议解决。因本合同引起的争议，双方应协商解决；"
        "协商不成的，提交合同签订地有管辖权的人民法院诉讼解决。\n"
        f"第{no + 1}条 生效。本合同自双方签字并加盖公章之日起生效，一式两份，双方各执一份。\n"
        f"{our}（盖章）\n{partner}（盖章）\n"
    )
    return head + "\n".join(body) + "\n" + tail


def daily_targets(total: int, days: int, rng: random.Random, today) -> list[int]:
    """按工作日/周末 + 正弦波动生成每天的新增合同数。"""
    weights = []
    for offset in range(days - 1, -1, -1):
        day = today - timedelta(days=offset)
        base = 3.0 if day.weekday() >= 5 else 9.0
        wave = 3.0 * math.sin(offset / 2.7) + 1.8 * math.cos(offset / 1.6)
        weights.append(max(1.2, base + wave + rng.uniform(-1.4, 1.4)))
    weights[-1] = max(weights[-1], 3.5)  # 今天仍有新增，但不制造"当天暴涨"
    scale = total / sum(weights)
    counts = [max(1, min(8, int(round(w * scale)))) for w in weights]
    # 最近三天的提交量收敛到 7 以内：这些单子 AI 当天就出结论，直接影响当天完成数
    for tail in range(1, 4):
        counts[-tail] = min(counts[-tail], 7)
    while sum(counts) > total:
        counts[counts.index(max(counts))] -= 1
    while sum(counts) < total:
        idx = min(range(len(counts)), key=lambda i: counts[i])
        if counts[idx] >= 8:
            break
        counts[idx] += 1
    return counts


def pick_status(rng: random.Random, recent: bool = False) -> str:
    """最近两天提交的单子大多还在流程里，这样待办列表才像真的。"""
    weights = [10, 40, 20, 14, 6, 10] if recent else [50, 10, 8, 12, 5, 11]
    return rng.choices(
        ["PASSED", "PENDING_LEGAL", "IN_LEGAL_REVIEW", "WAITING_BUSINESS",
         "PENDING_REREVIEW", "REJECTED"],
        weights=weights,
        k=1,
    )[0]


def findings_for_status(status: str, rng: random.Random) -> int:
    if status == "PASSED":
        return rng.choice([1, 1, 1, 2, 2, 3])
    if status == "REJECTED":
        return rng.choice([5, 5, 6, 6, 7, 8])
    if status == "WAITING_BUSINESS":
        return rng.choice([4, 4, 5, 5, 6])
    return rng.choice([2, 3, 3, 4, 4, 5, 6])


def make_score(chosen: list[dict]) -> tuple[int, dict]:
    levels = [item["level"] for item in chosen]
    risk_points = [
        {
            "name": item["name"],
            "risk_type": item["code"],
            "level": item["level"],
            "confidence": None,
            "points": WEIGHTS[item["level"]],
            "clause_number": f"第{index + 2}条",
        }
        for index, item in enumerate(chosen)
    ]
    raw = sum(point["points"] for point in risk_points)
    score = min(95, raw)
    grade = ("低" if score <= 20 else "较低" if score <= 40
             else "中等" if score <= 60 else "较高" if score <= 80 else "高")
    breakdown = {
        "risks": risk_points,
        "missing_clauses": [],
        "visual": [],
        "base_score": raw,
        "high_count": levels.count("HIGH"),
        "medium_count": levels.count("MEDIUM"),
        "low_count": levels.count("LOW"),
        "clause_cap": 20,
        "clause_caps_applied": [],
        "risk_score_after_clause_caps": raw,
        "raw_total": raw,
        "final_score": score,
        "cap": 95,
        "grade": grade,
        "formula_version": "v2-canonical-dedup",
    }
    return score, breakdown


def set_score(contract: Contract, score: int, grade: str) -> None:
    contract.risk_score = score
    breakdown = dict(contract.score_breakdown or {})
    breakdown["final_score"] = score
    breakdown["grade"] = grade
    contract.score_breakdown = breakdown


def shift_legacy_samples(db, days: int = 45) -> int:
    """把 2026-11-12 之后创建的历史测试样本整体前移，让最近两周的曲线只反映演示数据。

    这些样本原本集中在同一天导入，会在趋势图上形成一根突兀的尖峰。
    """
    rows = list(db.scalars(
        select(Contract)
        .where(Contract.stored_filename.notlike(TAG + "%"))
        .where(Contract.created_at >= datetime(2026, 11, 12))
    ))
    for contract in rows:
        contract.created_at = contract.created_at - timedelta(days=days)
        if contract.reviewed_at:
            contract.reviewed_at = contract.reviewed_at - timedelta(days=days)
        if contract.claimed_at:
            contract.claimed_at = contract.claimed_at - timedelta(days=days)
        contract.updated_at = contract.updated_at - timedelta(days=days) if contract.updated_at else contract.created_at
    # 对应的评审与风险时间同步平移，保持时间线自洽
    ids = [c.id for c in rows]
    if ids:
        for review in db.scalars(select(ContractReview).where(ContractReview.contract_id.in_(ids))):
            for attr in ("claimed_at", "submitted_at", "created_at", "updated_at"):
                value = getattr(review, attr)
                if value:
                    setattr(review, attr, value - timedelta(days=days))
    db.commit()
    return len(rows)


def rebalance_completion(db, rng: random.Random, today) -> dict:
    """按目标曲线重排"完成审核"时间。

    先用工作日 7 份 / 周末 3 份叠加正弦得到一条有起伏的目标曲线，再按提交先后从队列里
    依次取件分配，保证 reviewed_at >= created_at，且不会把历史合同集中压到今天。
    """
    window_start = today - timedelta(days=29)
    rows = [
        c for c in db.scalars(select(Contract).where(Contract.status == "COMPLETED"))
        if c.reviewed_at and c.created_at.date() >= window_start
    ]
    if not rows:
        return {"rebalanced": 0}
    rows.sort(key=lambda c: (c.created_at, c.id))

    days = []
    cursor = window_start
    while cursor <= today:
        days.append(cursor)
        cursor += timedelta(days=1)

    curve = []
    for index, day in enumerate(days):
        base = 3.0 if day.weekday() >= 5 else 7.0
        wave = 1.9 * math.sin(index / 2.4) + 1.1 * math.cos(index / 1.7)
        curve.append(max(2, int(round(base + wave))))

    target_total = len(rows)
    scale = target_total / max(1, sum(curve))
    curve = [max(1, int(round(value * scale))) for value in curve]
    # 把误差补到最闲的日子上，避免最后一天被撑爆
    while sum(curve) < target_total:
        candidate = min(range(len(curve)), key=lambda i: curve[i])
        curve[candidate] += 1
    while sum(curve) > target_total:
        candidate = max(range(len(curve)), key=lambda i: curve[i])
        if curve[candidate] <= 1:
            break
        curve[candidate] -= 1

    now = utcnow()
    created_on_day = {}
    for contract in rows:
        key = contract.created_at.date()
        created_on_day[key] = created_on_day.get(key, 0) + 1

    index = 0
    for position, (day, quota) in enumerate(zip(days, curve)):
        if position == len(days) - 1:
            # 今天提交又完成的单子只能算今天，先占掉额度，避免再叠加一整个配额
            quota = max(0, quota - created_on_day.get(day, 0))
        taken = 0
        while index < len(rows) and taken < quota:
            contract = rows[index]
            if contract.created_at.date() > day:
                break
            hour = rng.randint(9, 17)
            stamp = datetime(day.year, day.month, day.day, hour, rng.randint(0, 59), rng.randint(0, 59))
            if stamp < contract.created_at:
                stamp = contract.created_at + timedelta(minutes=rng.randint(30, 150))
            if stamp > now:
                stamp = now - timedelta(minutes=rng.randint(5, 60))
            contract.reviewed_at = stamp
            if contract.updated_at and contract.updated_at > stamp:
                contract.updated_at = stamp
            index += 1
            taken += 1

    # 队列里剩下的：补到最近两周里当天最闲的一天，避免又堆出一个尖峰
    used = {}
    for contract in rows[:index]:
        used[contract.reviewed_at.date()] = used.get(contract.reviewed_at.date(), 0) + 1
    # 今天当天提交并出结论的单子已经算过，剩余件不要再往今天堆
    used[today] = max(used.get(today, 0), created_on_day.get(today, 0))
    spare_cursor = 0
    while index < len(rows):
        contract = rows[index]
        candidates = [
            d for d in days[-10:]
            if d >= contract.created_at.date() and (d != today or used.get(d, 0) < 9)
        ]
        if candidates:
            # 轮转分摊，而不是全压在最近一天
            day = candidates[spare_cursor % len(candidates)]
            spare_cursor += 1
        else:
            day = contract.created_at.date()
        stamp = datetime(day.year, day.month, day.day, rng.randint(9, 17),
                         rng.randint(0, 59), rng.randint(0, 59))
        if stamp < contract.created_at:
            stamp = contract.created_at + timedelta(minutes=rng.randint(30, 150))
        if stamp > now:
            stamp = now - timedelta(minutes=rng.randint(5, 60))
        contract.reviewed_at = stamp
        used[day] = used.get(day, 0) + 1
        index += 1

    db.commit()
    return {"rebalanced": len(rows)}


def shift_legacy_samples(db, days: int = 45) -> int:
    """把 2026-11-12 之后创建的历史测试样本整体前移，让最近两周的曲线只反映演示数据。

    这些样本原本集中在同一天导入，会在趋势图上形成一根突兀的尖峰。
    """
    rows = list(db.scalars(
        select(Contract)
        .where(Contract.stored_filename.notlike(TAG + "%"))
        .where(Contract.created_at >= datetime(2026, 11, 12))
    ))
    for contract in rows:
        contract.created_at = contract.created_at - timedelta(days=days)
        if contract.reviewed_at:
            contract.reviewed_at = contract.reviewed_at - timedelta(days=days)
        if contract.claimed_at:
            contract.claimed_at = contract.claimed_at - timedelta(days=days)
        contract.updated_at = contract.updated_at - timedelta(days=days) if contract.updated_at else contract.created_at
    # 对应的评审与风险时间同步平移，保持时间线自洽
    ids = [c.id for c in rows]
    if ids:
        for review in db.scalars(select(ContractReview).where(ContractReview.contract_id.in_(ids))):
            for attr in ("claimed_at", "submitted_at", "created_at", "updated_at"):
                value = getattr(review, attr)
                if value:
                    setattr(review, attr, value - timedelta(days=days))
    db.commit()
    return len(rows)


def retire_stale_pending(db, keep: int = 12) -> int:
    """把两个月前就挂着的待审老样本收口为"已通过"，避免大屏出现 80 份积压。

    只动 2026-11-01 之前创建、且从未被领取过的待法务合同；保留最近的 ``keep`` 份继续待办。
    """
    rows = list(db.scalars(
        select(Contract)
        .where(Contract.workflow_status == "PENDING_LEGAL")
        .where(Contract.created_at < datetime(2026, 11, 1))
        .order_by(Contract.created_at.desc())
    ))
    if len(rows) <= keep:
        return 0
    reviewer_id = db.scalar(select(User.id).where(User.username == "reviewer"))
    changed = 0
    for contract in rows[keep:]:
        contract.workflow_status = "PASSED"
        contract.last_conclusion = "PASS"
        contract.reviewed_at = contract.created_at + timedelta(days=2, hours=3)
        contract.updated_at = contract.reviewed_at
        if not db.scalar(select(ContractReview.id).where(ContractReview.contract_id == contract.id)):
            db.add(ContractReview(
                contract_id=contract.id,
                contract_version=1,
                review_round=1,
                reviewer_id=reviewer_id,
                ai_review_version=contract.review_version or 1,
                status="SUBMITTED",
                conclusion="PASS",
                opinion="历史样本归档：条款已按意见修订，同意通过。",
                claimed_at=contract.created_at + timedelta(days=1),
                submitted_at=contract.reviewed_at,
                created_at=contract.created_at + timedelta(days=1),
                updated_at=contract.reviewed_at,
            ))
        changed += 1
    db.commit()
    return changed


def clean(db) -> int:
    rows = list(db.scalars(select(Contract).where(Contract.stored_filename.like(TAG + "%"))))
    for contract in rows:
        db.delete(contract)
    db.commit()
    return len(rows)


def seed(db, count: int) -> dict:
    rng = random.Random(SEED)
    now = utcnow()
    today = now.date()

    users = {user.username: user.id for user in db.scalars(select(User))}
    business_pool = [users["bus1"]] * 66 + [users["bus2"]] * 24 + [users["admin"]] * 10
    reviewers = [users["reviewer"], users["reviewer2"]]

    counts = daily_targets(count, 30, rng, today)
    plan: list[tuple[datetime, int]] = []
    for offset, per_day in enumerate(counts):
        day = today - timedelta(days=29 - offset)
        for _ in range(per_day):
            hour = rng.randint(8, 11) if rng.random() < 0.55 else rng.randint(13, 17)
            stamp = datetime(day.year, day.month, day.day, hour, rng.randint(0, 59), rng.randint(0, 59))
            plan.append((stamp, offset))
    plan.sort()

    created_contracts = []
    completion_quota: dict = {}
    stats = {"contracts": 0, "findings": 0, "reviews": 0, "versions": 0, "notifications": 0}

    for index, (created_at, offset) in enumerate(plan):
        if created_at > now:
            created_at = now - timedelta(minutes=rng.randint(20, 120))

        owner_id = rng.choice(business_pool)
        contract_type = rng.choice(TYPE_MIX)
        template = rng.choice(TYPE_TEMPLATES[contract_type])
        title = template.format(
            year=2026,
            goods=rng.choice(GOODS),
            batch=rng.randint(1, 4),
            project=rng.choice(PROJECTS),
            post=rng.choice(POSTS),
            amount=rng.choice([120, 260, 380, 500, 800]),
        )
        partner = rng.choice(PARTNER_BY_TYPE[contract_type])
        amount = rng.choice([32, 48, 65, 88, 120, 156, 210, 280, 360, 480, 620, 860, 1200])
        amount_text = f"{amount}万元" if rng.random() < 0.6 else f"{amount},0000.00"

        status = pick_status(rng, recent=offset >= 28)
        workflow = status
        wanted = min(findings_for_status(status, rng), len(RISK_LIBRARY))
        pool = list(range(len(RISK_LIBRARY)))
        chosen_positions: list[int] = []
        for _ in range(wanted):
            pos = rng.choices(pool, weights=[RISK_PICK_WEIGHTS[p] for p in pool], k=1)[0]
            chosen_positions.append(pos)
            pool.remove(pos)

        chosen = []
        for pos in chosen_positions:
            code, name, level, category, clause, evidence, reason, impact, suggestion, fix = RISK_LIBRARY[pos]
            # 等级小幅波动：同一类型有时判低一级，显得不是死板规则
            if level == "HIGH" and rng.random() < 0.22:
                level = "MEDIUM"
            elif level == "MEDIUM" and rng.random() < 0.12:
                level = "LOW"
            chosen.append({
                "pos": pos, "code": code, "name": name, "level": level,
                "category": category, "clause": clause, "evidence": evidence,
                "reason": reason, "impact": impact, "suggestion": suggestion, "fix": fix,
            })

        chosen.sort(key=lambda item: item["pos"], reverse=True)
        for order, item in enumerate(chosen):
            item["clause_number"] = f"第{order + 2}条"

        score, breakdown = make_score(chosen)
        if status == "REJECTED" and score < 61:
            score = min(95, score + 15)
        if status == "PASSED" and score > 60:
            score = max(8, score - 25)
        grade = ("低" if score <= 20 else "较低" if score <= 40
                 else "中等" if score <= 60 else "较高" if score <= 80 else "高")
        breakdown["final_score"] = score
        breakdown["grade"] = grade

        text = build_text(OUR_COMPANY, partner, amount_text, chosen)
        stored = f"{TAG}{SEED}-{index:04d}.docx"
        digest = hashlib.sha256(stored.encode()).hexdigest()

        contract = Contract(
            owner_id=owner_id,
            name=title,
            original_filename=f"{title}.docx",
            stored_filename=stored,
            file_type="docx",
            file_size=rng.randint(120_000, 2_400_000),
            sha256=digest,
            status="COMPLETED",
            contract_type=contract_type,
            classification={"contract_type": contract_type, "confidence": round(rng.uniform(0.86, 0.98), 2)},
            normalized_text=text,
            review_version=1,
            risk_score=score,
            score_breakdown=breakdown,
            summary={
                "overall_assessment": (
                    f"本次审核共识别{len(chosen)}项风险，其中高风险{breakdown['high_count']}项、"
                    f"中风险{breakdown['medium_count']}项，综合评分{score}分，"
                    "建议按修改意见调整后再行签署。"
                ) if status != "PASSED" else (
                    f"本次审核共识别{len(chosen)}项风险，未发现重大条款缺失，"
                    f"综合评分{score}分，可按流程提交签署。"
                ),
                "signing_recommendation": (
                    "NOT_RECOMMENDED" if status == "REJECTED"
                    else "RECOMMENDED_AFTER_REVISION" if status in {"WAITING_BUSINESS", "PENDING_LEGAL", "IN_LEGAL_REVIEW"}
                    else "RECOMMENDED"
                ),
                "top_issues": [item["name"] for item in chosen[:3]],
                "priority_actions": [item["suggestion"][:60] for item in chosen[:2]],
            },
            warnings=[],
            partner_name=partner,
            amount=amount_text,
            business_context=BUSINESS_MEMO[contract_type],
            our_party_role=rng.choice(["BUYER", "SUPPLIER", "ANY"]),
            version=2 if status in {"PENDING_REREVIEW", "WAITING_BUSINESS"} and rng.random() < 0.4 else 1,
            workflow_status=workflow,
            ai_review_target=workflow,
        )

        # 审核完成时间：AI 预审当天出结果；人工结论滞后 1—5 天。配额在全部生成后统一再平衡
        if status in {"PENDING_LEGAL", "IN_LEGAL_REVIEW"}:
            reviewed_at = created_at + timedelta(minutes=rng.randint(25, 180))
        else:
            lag_days = rng.choices([1, 2, 3, 4, 5], weights=[30, 28, 20, 14, 8])[0]
            # 不允许滞后到未来：离今天越近，允许的滞后越短，避免全部被压到今天
            lag_days = max(0, min(lag_days, (today - created_at.date()).days))
            reviewed_at = created_at + timedelta(days=lag_days,
                                                 hours=rng.randint(-2, 5),
                                                 minutes=rng.randint(0, 59))
        if reviewed_at > now:
            # 超出当前时刻就把滞后减一天，绝不把历史合同"压"到今天
            lag_days = max(0, lag_days - 1) if status not in {"PENDING_LEGAL", "IN_LEGAL_REVIEW"} else 0
            reviewed_at = created_at + timedelta(days=lag_days, hours=rng.randint(0, 4),
                                                 minutes=rng.randint(0, 59))
            if reviewed_at > now:
                reviewed_at = min(created_at + timedelta(minutes=rng.randint(40, 150)), now)
        contract.reviewed_at = max(reviewed_at, created_at + timedelta(minutes=20))
        contract.last_conclusion = (
            "PASS" if status in {"PASSED", "PENDING_REREVIEW"}
            else "REJECT" if status == "REJECTED"
            else "REVISE" if status == "WAITING_BUSINESS"
            else None
        )
        contract.created_at = created_at
        contract.updated_at = contract.reviewed_at
        if status == "IN_LEGAL_REVIEW":
            contract.claimed_by_id = rng.choice(reviewers)
            contract.claimed_at = contract.reviewed_at + timedelta(hours=rng.randint(1, 20))
            contract.claimed_at = min(contract.claimed_at, now)

        db.add(contract)
        db.flush()
        stats["contracts"] += 1

        # 风险明细
        for order, item in enumerate(chosen):
            page = rng.randint(1, 14)
            db.add(RiskFinding(
                contract_id=contract.id,
                review_version=1,
                risk_type=item["code"],
                risk_name=item["name"],
                category=item["category"],
                risk_level=item["level"],
                original_clause=item["clause"],
                evidence=item["evidence"],
                page_number=page,
                bbox=None,
                clause_number=item["clause_number"],
                reason=item["reason"],
                potential_impact=item["impact"],
                matched_rule=item["code"] if rng.random() < 0.55 else None,
                suggestion=item["suggestion"],
                suggested_clause=item["fix"],
                confidence=round(rng.uniform(0.74, 0.97), 2),
                source=rng.choices(["RULE", "LLM", "HYBRID"], weights=[45, 30, 25])[0],
                provider=rng.choices(["qwen", "local"], weights=[60, 40])[0],
                model="qwen3.8-max-0902",
                prompt_version="v3",
                reviewed_at=contract.reviewed_at,
                created_at=contract.reviewed_at,
                updated_at=contract.reviewed_at,
            ))
            stats["findings"] += 1

        # 版本快照
        db.add(ContractVersion(
            contract_id=contract.id,
            version_no=1,
            stored_filename=stored,
            original_filename=contract.original_filename,
            file_type="docx",
            file_size=contract.file_size,
            sha256=digest,
            uploaded_by_id=owner_id,
            change_note="业务初始提交",
            origin="BUSINESS",
            is_current=contract.version == 1,
            created_at=created_at,
            updated_at=created_at,
        ))
        stats["versions"] += 1
        if contract.version == 2:
            db.add(ContractVersion(
                contract_id=contract.id,
                version_no=2,
                stored_filename=stored.replace(".docx", "-v2.docx"),
                original_filename=contract.original_filename.replace(".docx", "-V2.docx"),
                file_type="docx",
                file_size=contract.file_size + rng.randint(2000, 20000),
                sha256=hashlib.sha256((stored + "v2").encode()).hexdigest(),
                uploaded_by_id=owner_id,
                change_note="按法务意见调整责任上限与付款账期后重新提交",
                origin="BUSINESS",
                is_current=True,
                created_at=contract.reviewed_at,
                updated_at=contract.reviewed_at,
            ))
            stats["versions"] += 1

        # 审核轮次
        if status in {"PASSED", "REJECTED", "WAITING_BUSINESS", "PENDING_REREVIEW"}:
            conclusion = (
                "PASS" if status in {"PASSED", "PENDING_REREVIEW"}
                else "REJECT" if status == "REJECTED"
                else "REVISE"
            )
            reviewer_id = rng.choice(reviewers)
            db.add(ContractReview(
                contract_id=contract.id,
                contract_version=1,
                review_round=1,
                reviewer_id=reviewer_id,
                ai_review_version=1,
                status="SUBMITTED",
                conclusion=conclusion,
                opinion=(
                    "条款整体可用，责任上限与付款账期已按意见修正，同意通过。" if conclusion == "PASS"
                    else "存在无上限赔偿与单方解除条款，风险敞口不可接受，不予签署。" if conclusion == "REJECT"
                    else "请业务与对方协商责任上限、付款账期与验收标准后再提交复审。"
                ),
                internal_note="已核对对方营业执照与授权文件。",
                claimed_at=contract.reviewed_at - timedelta(hours=rng.randint(1, 30)),
                submitted_at=contract.reviewed_at,
                created_at=contract.reviewed_at - timedelta(hours=rng.randint(1, 30)),
                updated_at=contract.reviewed_at,
            ))
            stats["reviews"] += 1
        elif status == "IN_LEGAL_REVIEW":
            db.add(ContractReview(
                contract_id=contract.id,
                contract_version=1,
                review_round=1,
                reviewer_id=contract.claimed_by_id,
                ai_review_version=1,
                status="CLAIMED",
                claimed_at=contract.claimed_at,
                created_at=contract.claimed_at,
                updated_at=contract.claimed_at,
            ))
            stats["reviews"] += 1

        created_contracts.append(contract)

    # 正在跑的 AI 预审：让"处理中合同"有真实数字，列表里也能看到流转中的单子
    pipeline_seeds = [
        ("AI_PROCESSING", "PARSING", "供应链数字化系统定制开发合同", "天成软件有限公司", "SOFTWARE", 2),
        ("AI_PROCESSING", "ANALYZING", "2026年度精密轴承采购合同", "恒锐精密股份有限公司", "PURCHASE", 2),
        ("AI_PROCESSING", "ANALYZING", "智慧园区运维服务外包合同", "云启数据股份有限公司", "OUTSOURCING", 1),
        ("AI_PROCESSING", "PARSED", "工业相机批量采购合同", "启明电子有限公司", "PURCHASE", 1),
        ("AI_PROCESSING", "ANALYZING", "管理平台软件开发合同", "天成软件有限公司", "SOFTWARE", 0),
    ]
    for offset, (workflow, ai_status, title, partner, ctype, day_back) in enumerate(pipeline_seeds):
        stamp = now - timedelta(days=day_back, hours=1, minutes=offset * 7)
        stored = f"{TAG}{SEED}-live-{offset:02d}.docx"
        contract = Contract(
            owner_id=rng.choice(business_pool),
            name=title,
            original_filename=f"{title}.docx",
            stored_filename=stored,
            file_type="docx",
            file_size=rng.randint(180_000, 1_600_000),
            sha256=hashlib.sha256(stored.encode()).hexdigest(),
            status=ai_status,
            contract_type=ctype,
            classification={},
            normalized_text=f"{OUR_COMPANY}与{partner}就{title}事项达成的合同草案。",
            review_version=0,
            risk_score=0,
            score_breakdown={},
            summary={},
            warnings=[],
            partner_name=partner,
            amount=f"{rng.choice([65, 88, 120, 210])}万元",
            business_context=BUSINESS_MEMO[ctype],
            our_party_role="ANY",
            version=1,
            workflow_status=workflow,
            ai_review_target="PENDING_LEGAL",
            created_at=stamp,
            updated_at=stamp,
        )
        db.add(contract)
        db.flush()
        db.add(ContractVersion(
            contract_id=contract.id, version_no=1, stored_filename=stored,
            original_filename=contract.original_filename, file_type="docx",
            file_size=contract.file_size, sha256=contract.sha256,
            uploaded_by_id=contract.owner_id, change_note="业务提交，AI 预审进行中",
            origin="BUSINESS", is_current=True, created_at=stamp, updated_at=stamp,
        ))
        created_contracts.append(contract)
        stats["contracts"] += 1
        stats["versions"] += 1

    # 通知：给法务与经办人各留几条未读，铃铛才有小红点
    recent = [c for c in created_contracts if c.workflow_status in
              {"PENDING_LEGAL", "WAITING_BUSINESS", "IN_LEGAL_REVIEW", "PENDING_REREVIEW"}][-14:]
    for contract in recent:
        if contract.workflow_status == "PENDING_LEGAL":
            db.add(Notification(
                user_id=users["reviewer"],
                actor_id=contract.owner_id,
                type="CONTRACT_RESUBMITTED",
                title=f"{contract.name} 已提交待审核",
                body="业务已提交合同，请从共享审核池领取。",
                contract_id=contract.id,
                created_at=contract.created_at,
            ))
        if contract.workflow_status == "WAITING_BUSINESS":
            db.add(Notification(
                user_id=contract.owner_id,
                actor_id=users["reviewer"],
                type="CONTRACT_REVISION_REQUIRED",
                title=f"{contract.name} 需协商修改",
                body="法务已退回，请与对方协商责任上限与付款账期。",
                contract_id=contract.id,
                created_at=contract.reviewed_at,
            ))
        stats["notifications"] += 1

    db.commit()
    rebalance_completion(db, rng, today)
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="演示数据灌入（仅影响 seeded- 前缀的合同）")
    parser.add_argument("--count", type=int, default=180)
    parser.add_argument("--clean", action="store_true", help="删除本脚本灌入的全部数据")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    with SessionLocal() as db:
        if args.clean:
            removed = clean(db)
            print(f"已删除演示合同 {removed} 份（关联的风险、评审、版本、通知一并级联删除）")
            return

        existing = db.scalar(select(func.count()).select_from(Contract)) or 0
        print(f"当前合同总数：{existing}")
        if args.dry_run:
            print(f"将灌入 {args.count} 份演示合同")
            return

        clean(db)
        shifted = shift_legacy_samples(db)
        if shifted:
            print(f"历史测试样本前移 {shifted} 份，避免近两周曲线出现单点尖峰")
        retired = retire_stale_pending(db)
        if retired:
            print(f"历史积压归档：{retired} 份两个月前的待审样本已标记为审核通过")
        result = seed(db, args.count)
        total = db.scalar(select(func.count()).select_from(Contract)) or 0
        print("完成：", result)
        print(f"合同总数：{total}")


if __name__ == "__main__":
    main()
