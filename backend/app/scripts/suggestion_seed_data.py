# -*- coding: utf-8 -*-
"""Starter entries for the enterprise risk-treatment suggestion library.

These are demonstration policies supplied with the project; an administrator is
expected to review and adapt them before production use.  They are seeded only
when the library is empty, so operator edits are never overwritten.
"""

SUGGESTION_DATA = [
    {
        "risk_type": "UNLIMITED_LIABILITY",
        "applicable_contract_types": [],
        "party_role": "ANY",
        "condition_text": "任何出现“无限责任/不受限制的赔偿责任”表述的条款",
        "name": "责任上限：以合同金额为限",
        "description": "任何一方不得承担无限责任。累计赔偿责任原则上以合同总金额为上限，故意或重大过失依法不得限制的责任除外。",
        "recommended_action": "REPLACE",
        "template_text": "除故意或重大过失依法不得限制的责任外，任何一方因本合同承担的累计赔偿责任不超过合同总金额；间接损失、可得利益损失及商誉损失不予赔偿。",
        "alternatives": [
            {"label": "备选：以已付金额为限", "text": "累计赔偿责任不超过守约方已实际支付金额的 100%。"},
            {"label": "备选：直接损失为限", "text": "赔偿范围限于违约方可合理预见的直接损失。"},
        ],
        "is_mandatory": True,
        "standard_code": "STD_LIABILITY",
        "priority": 90,
    },
    {
        "risk_type": "ASYMMETRIC_LIABILITY",
        "applicable_contract_types": [],
        "party_role": "ANY",
        "condition_text": "仅一方承担违约责任或双方责任明显不对等",
        "name": "违约责任对等化",
        "description": "双方违约责任应当对等，避免仅约束一方或赔偿标准明显失衡。",
        "recommended_action": "REPLACE",
        "template_text": "双方应就同类违约行为承担同等标准的违约责任；一方违约给对方造成损失的，应赔偿对方可证明的直接损失。",
        "alternatives": [
            {"label": "备选：按比例对等", "text": "双方违约责任按其过错程度及造成的损失比例承担。"}
        ],
        "is_mandatory": True,
        "standard_code": "STD_LIABILITY",
        "priority": 85,
    },
    {
        "risk_type": "EXCESSIVE_LIQUIDATED_DAMAGES",
        "applicable_contract_types": [],
        "party_role": "ANY",
        "condition_text": "固定比例违约金高于合同金额 30% 或明显偏离实际损失",
        "name": "违约金比例调整",
        "description": "固定违约金比例应当与实际损失相当，过高的违约金存在被调整的风险，建议改为按日计算并设置上限。",
        "recommended_action": "REPLACE",
        "template_text": "逾期履行的一方应按逾期部分金额的每日 0.05% 支付违约金，累计不超过合同总金额的 20%；给对方造成实际损失的，另行赔偿差额部分。",
        "alternatives": [
            {"label": "备选：与实际损失挂钩", "text": "违约金以守约方实际损失为限，最高不超过合同总金额的 20%。"}
        ],
        "is_mandatory": False,
        "standard_code": "STD_LIABILITY",
        "priority": 70,
    },
    {
        "risk_type": "LONG_PAYMENT_TERM",
        "applicable_contract_types": ["PURCHASE", "OUTSOURCING", "TECH_SERVICE"],
        "party_role": "BUYER",
        "condition_text": "付款期限超过验收后 60 日或约定“自然日/180 日”等超长账期",
        "name": "付款期限不超过 60 日",
        "description": "作为采购方，应在验收合格并收到合规发票后 60 日内付款，避免过长账期影响供应商合作与合规审计。",
        "recommended_action": "REPLACE",
        "template_text": "甲方应在验收合格并收到乙方开具的合规发票后 60 日内支付相应合同价款。",
        "alternatives": [
            {"label": "备选：分期付款", "text": "合同价款按 30%、60%、10% 分三期支付，最后一期于质保期满后 30 日内支付。"}
        ],
        "is_mandatory": True,
        "standard_code": "STD_PAYMENT",
        "priority": 80,
    },
    {
        "risk_type": "SUBJECTIVE_ACCEPTANCE",
        "applicable_contract_types": ["PURCHASE", "OUTSOURCING", "TECH_SERVICE", "SOFTWARE"],
        "party_role": "BUYER",
        "condition_text": "验收标准由一方主观决定，如“以甲方满意为准”",
        "name": "验收标准客观化",
        "description": "验收应当依据客观、可验证的标准与期限，避免单方主观判断导致交付无限期拖延。",
        "recommended_action": "REPLACE",
        "template_text": "乙方交付后 10 个工作日内，甲方应依据附件《验收标准》完成验收并出具书面意见；逾期未提出书面异议的，视为验收合格。",
        "alternatives": [
            {"label": "备选：第三方检测", "text": "验收争议由双方共同认可的第三方检测机构出具意见，费用由责任方承担。"}
        ],
        "is_mandatory": True,
        "standard_code": "STD_ACCEPTANCE",
        "priority": 78,
    },
    {
        "risk_type": "UNILATERAL_TERMINATION",
        "applicable_contract_types": [],
        "party_role": "ANY",
        "condition_text": "一方可无条件、无理由解除合同且无需承担任何责任",
        "name": "解除权对等并设置补救期",
        "description": "单方解除权需具备合理边界：明确解除事由、书面通知期限，并给予对方合理补救期。",
        "recommended_action": "LIMIT",
        "template_text": "任何一方解除合同应提前 30 日书面通知对方；因对方违约解除的，应给予不少于 15 日的书面补救期，补救期满仍未改正的方可解除。",
        "alternatives": [
            {"label": "备选：仅重大违约可解除", "text": "仅在对方构成根本违约且经书面催告 30 日仍未履行时，方可解除合同。"}
        ],
        "is_mandatory": True,
        "standard_code": "STD_TERMINATION",
        "priority": 85,
    },
    {
        "risk_type": "UNILATERAL_MODIFICATION",
        "applicable_contract_types": [],
        "party_role": "ANY",
        "condition_text": "一方可单方修改合同内容且对方无权提出异议",
        "name": "变更须双方书面确认",
        "description": "合同变更应由双方协商一致并以书面（含电子签）形式确认，单方通知不构成变更。",
        "recommended_action": "REPLACE",
        "template_text": "本合同的任何变更、补充均须经双方授权代表书面签署（含可靠的电子签名）后生效，单方通知或内部文件不构成对本合同的变更。",
        "alternatives": [],
        "is_mandatory": True,
        "standard_code": "STD_CHANGE",
        "priority": 82,
    },
    {
        "risk_type": "OVERBROAD_IP_OWNERSHIP",
        "applicable_contract_types": ["TECH_SERVICE", "SOFTWARE", "COOPERATION", "OUTSOURCING"],
        "party_role": "SUPPLIER",
        "condition_text": "约定既有知识产权无偿归对方所有，或新成果归属约定过于宽泛",
        "name": "知识产权归属分层约定",
        "description": "区分既有知识产权与新增成果：既有权利仍归原权利人，新增成果按投入与使用范围约定归属及授权。",
        "recommended_action": "REPLACE",
        "template_text": "双方各自既有知识产权仍归原权利人所有。基于本项目新产生的成果，其著作权归甲方所有，乙方保留在不披露甲方保密信息前提下复用通用技术组件的权利；甲方就新成果向乙方授予必要的使用许可。",
        "alternatives": [
            {"label": "备选：共有成果", "text": "新产生成果由双方共有，任何一方可自行实施，对外许可须经另一方书面同意。"}
        ],
        "is_mandatory": False,
        "standard_code": "STD_IP",
        "priority": 72,
    },
    {
        "risk_type": "OVERBROAD_CONFIDENTIALITY",
        "applicable_contract_types": ["NDA", "COOPERATION", "OUTSOURCING", "EMPLOYMENT"],
        "party_role": "ANY",
        "condition_text": "保密义务无期限、范围过宽或缺少法定例外",
        "name": "保密范围与期限限定",
        "description": "保密信息应有明确范围与期限，并保留已公开信息、独立开发、依法披露等例外。",
        "recommended_action": "LIMIT",
        "template_text": "保密义务自披露之日起持续 3 年（商业秘密在其保密状态存续期间持续有效）。已公开信息、接收方独立开发的信息、依法应向监管机关披露的信息不属于保密信息，但接收方应在披露前及时通知披露方。",
        "alternatives": [
            {"label": "备选：5 年期限", "text": "保密义务期限为 5 年，商业秘密除外。"}
        ],
        "is_mandatory": False,
        "standard_code": "STD_CONFIDENTIAL",
        "priority": 68,
    },
    {
        "risk_type": "MISSING_DISPUTE_RESOLUTION",
        "applicable_contract_types": [],
        "party_role": "ANY",
        "condition_text": "合同未约定争议解决方式或管辖地明显不利",
        "name": "补充争议解决条款",
        "description": "补充明确的争议解决方式与管辖地，优先约定我方所在地法院或双方认可的仲裁机构。",
        "recommended_action": "ADD",
        "template_text": "因本合同引起的争议，双方应先行友好协商；协商不成的，任何一方可向甲方所在地有管辖权的人民法院提起诉讼。",
        "alternatives": [
            {"label": "备选：仲裁", "text": "争议提交双方约定的仲裁委员会按其届时有效的仲裁规则仲裁，裁决为终局。"}
        ],
        "is_mandatory": True,
        "standard_code": "STD_DISPUTE",
        "priority": 75,
    },
    {
        "risk_type": "RIGHTS_OBLIGATIONS_IMBALANCE",
        "applicable_contract_types": [],
        "party_role": "ANY",
        "condition_text": "整体权利义务明显失衡，单方权利过多或义务过重",
        "name": "整体权利义务平衡调整",
        "description": "对失衡条款逐项调整：权利与义务对等、责任与收益匹配，必要时通过补充协议明确双方边界。",
        "recommended_action": "NEGOTIATE",
        "template_text": "双方应在补充协议中逐项确认权利义务边界：一方享有的单方权利应设置相应通知、补救或补偿机制，避免权利义务显著失衡。",
        "alternatives": [],
        "is_mandatory": False,
        "standard_code": None,
        "priority": 60,
    },
]
