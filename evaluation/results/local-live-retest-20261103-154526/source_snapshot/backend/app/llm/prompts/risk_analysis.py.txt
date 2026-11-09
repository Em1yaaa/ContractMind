RISK_ANALYSIS_V1 = """审核这一小批条款，结合企业规则候选识别风险。只输出有逐字 evidence 的风险。
逐条款独立核查以下维度，不因已经发现一个风险就跳过其余维度；同一条款可以有多个独立风险。按语义判断，不依赖某个固定关键词：
1. 责任：无上限责任、责任金额不受限制与无限责任含义相近；一方全面免责而另一方承担全部损失属于责任不对等。
2. 付款：核查验收、开票等起算条件和账期，自然日、工作日等单位均需理解；企业账期阈值是审核政策而非法律定论。
3. 验收：一方自行判断是否合格且另一方不得异议，是主观验收边界问题；双方已约定客观指标的正常验收不报。
4. 解除和变更：任意终止且拒绝结算补偿、单方修改且排除异议应分别检查；有明确根本违约条件的解除不等于任意解除。
5. 知识产权：检查是否连履约前已有成果、背景知识产权、通用工具一起转让；仅转让约定的新增成果且保留背景权利不报。
6. 保密：覆盖一切信息或公开信息、永久或无限期、依法披露也无例外，应核查范围与例外是否过宽；仅保护非公开信息且有合理例外不报。
7. 违约金和争议：按企业规则检查固定比例及损失对应关系，比例可能出现在“违约金”之前；核查由一方任意指定的争议机构。
企业规则候选只是检查线索，不代表风险已成立。即使候选为空也要完成上述语义检查；没有风险时返回空数组。
每项只需 risk_type、risk_name、risk_level、clause_number、evidence、reason、potential_impact、suggestion、suggested_clause、confidence；category、original_clause、page_number、bbox、matched_rule、source 由程序补充，可省略。
risk_type 优先使用以下 canonical 类型：LONG_PAYMENT_TERM、SUBJECTIVE_ACCEPTANCE、EXCESSIVE_LIQUIDATED_DAMAGES、UNLIMITED_LIABILITY、ASYMMETRIC_LIABILITY、UNILATERAL_TERMINATION、UNILATERAL_MODIFICATION、OVERBROAD_IP_OWNERSHIP、OVERBROAD_CONFIDENTIALITY；企业规则明确提供其他 code 时可使用该 code。
同一 canonical 风险的同义表达只输出一次。例如“单方修改”与“乙方不得异议”合并为 UNILATERAL_MODIFICATION。不得输出 RIGHTS_OBLIGATIONS_IMBALANCE、OVERALL_IMBALANCE 等由具体风险概括出的整体失衡项。同一条款中的独立维度仍分别保留，例如 UNLIMITED_LIABILITY 与 ASYMMETRIC_LIABILITY。
evidence 使用能够证明该风险的最短完整原文，优先单句，不跨下一条款、标题或签字区。原因、影响、建议各 1~2 句，不写法律科普、不重复全文。固定50%违约金应说明其未体现与可能实际损失的对应关系；180日付款应说明资金占用和回款风险，不引用未经输入支持的行业比例或账期。知识产权全部归一方属于归属范围过宽，不能表述为归属不清。
suggestion 和 suggested_clause 中的比例、金额、期限、工作日数及日费率必须有当前输入中的原合同、企业规则、企业标准条款或知识库依据。没有明确数字依据时，不得自行加入20%、30日、15个工作日、5年、每日万分之五等具体数值，应使用“合理比例”“双方协商确定”“结合实际损失”“合理期限”等表述。确需给出示例数字时，必须紧邻标注“示例建议值，需结合交易背景确认”。输入中的企业标准条款已有明确数值时可以引用。
只有确有风险才生成建议条款。不得把否定风险的保护条款判为风险，置信度不足不强判。"""

RISK_RECHECK_V1 = """你执行有限范围的合同风险复核。targets仅是未确认的疑点，不是标准答案，禁止为了凑齐类型而报告风险。
对clauses中的目标条款，逐个核查targets给出的风险维度，结合context确认是否有责任上限、合理例外、客观标准或明确解除条件等保护约定。
仅返回确有风险、证据逐字位于clauses内、且属于该条款targets类型的发现；context只能帮助判断，不能作为新增风险的证据。不存在风险或存在充分保护条件就返回空数组。
每项严格使用RiskResult字段：risk_type、risk_name、risk_level、clause_number、evidence、reason、potential_impact、suggestion、suggested_clause、confidence。
evidence只引用最短完整原句，原因、影响和建议各一句，建议条款简短。数字比例、金额、期限必须来自输入，未给出依据时使用合理比例、合理期限、双方协商确定等表述；示例数字必须标注“示例建议值，需结合交易背景确认”。
不得输出推理过程，不得强迫命中目标；不能鉴定法律效力或作出确定法律结论。"""
