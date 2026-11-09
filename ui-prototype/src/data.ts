export type RiskLevel = 'HIGH' | 'MEDIUM' | 'LOW'

export interface ContractRisk {
  id: string
  title: string
  canonical: string
  level: RiskLevel
  clause: string
  evidence: string
  reason: string
  impact: string
  suggestion: string
  suggestedClause: string
  confidence: number
}

export const contracts = [
  { id: 'CM-2026-0912-001', name: '采购合同（风险样例）', no: 'SYN-PURCHASE-RISK-001', type: '采购合同', party: '远岑技术有限公司', amount: '¥100,000', score: 95, high: 6, medium: 3, status: '审核完成', time: '今天 15:08' },
  { id: 'CM-2026-0912-002', name: '技术开发与系统交付合同', no: 'TEC-2026-024', type: '技术服务', party: '砺新软件研究有限公司', amount: '¥480,000', score: 78, high: 3, medium: 4, status: '待人工复核', time: '今天 14:31' },
  { id: 'CM-2026-0912-003', name: '运营支持服务外包合同', no: 'SER-2026-018', type: '服务外包', party: '衡越企业服务有限公司', amount: '¥260,000', score: 42, high: 1, medium: 3, status: '审核完成', time: '今天 13:46' },
  { id: 'CM-2026-0911-018', name: '办公场地租赁合同', no: 'LEA-2026-011', type: '租赁合同', party: '安澜资产运营有限公司', amount: '¥720,000', score: 31, high: 0, medium: 3, status: '审核完成', time: '昨天 17:22' },
  { id: 'CM-2026-0911-017', name: '年度产品销售框架合同', no: 'SAL-2026-006', type: '销售合同', party: '浦岳商贸有限公司', amount: '¥1,280,000', score: 64, high: 2, medium: 4, status: '审核完成', time: '昨天 16:07' },
  { id: 'CM-2026-0911-016', name: '工业备件采购合同', no: 'PUR-2026-006', type: '采购合同', party: '远岑供应链有限公司', amount: '¥600,000', score: 87, high: 4, medium: 3, status: '待人工复核', time: '昨天 15:18' },
]

export const risks: ContractRisk[] = [
  {
    id: 'risk-01', title: '赔偿责任未设置上限', canonical: 'UNLIMITED_LIABILITY', level: 'HIGH', clause: '第五条 · 赔偿安排', confidence: 96,
    evidence: '乙方承担无限责任，甲方不承担任何责任。',
    reason: '责任范围没有金额上限、损失类型或可预见性边界，且双方责任安排明显不对等。',
    impact: '乙方可能承担超过合同价值的不可控赔偿，重大损失将直接影响现金流与履约稳定性。',
    suggestion: '结合合同金额、保险范围与可预见直接损失设置累计责任上限，同时保留故意或重大过失等法定例外。',
    suggestedClause: '除故意、重大过失及依法不得限制的责任外，任一方累计赔偿责任以双方协商确定的合理上限为限。',
  },
  {
    id: 'risk-02', title: '固定违约金比例过高', canonical: 'EXCESSIVE_LIQUIDATED_DAMAGES', level: 'HIGH', clause: '第四条 · 违约责任', confidence: 94,
    evidence: '乙方违约时应支付合同总金额的50%作为违约金。',
    reason: '固定比例与具体违约情形、实际损失及履行程度没有关联。',
    impact: '轻微违约也可能触发高额赔偿，引发履约争议和条款调整风险。',
    suggestion: '按违约类型、持续时间和实际损失分层约定，保留合理调整机制。',
    suggestedClause: '违约金应结合违约程度、实际损失及合同履行情况，由双方协商确定合理比例。',
  },
  {
    id: 'risk-03', title: '单方任意解除合同', canonical: 'UNILATERAL_TERMINATION', level: 'HIGH', clause: '第六条 · 合同解除', confidence: 93,
    evidence: '甲方有权随时单方解除合同且无需补偿乙方。',
    reason: '解除权仅向甲方开放，未设置触发条件、通知期和已履行部分结算安排。',
    impact: '乙方前期投入、人员成本与已完成成果可能无法获得补偿。',
    suggestion: '限定解除事由，设置书面通知和补救期，并明确交接、结算及合理补偿。',
    suggestedClause: '一方严重违约且在合理补救期内未改正的，另一方可书面解除合同；双方应结算已履行部分。',
  },
  {
    id: 'risk-04', title: '单方修改合同内容', canonical: 'UNILATERAL_MODIFICATION', level: 'HIGH', clause: '第七条 · 合同变更', confidence: 95,
    evidence: '甲方可单方修改合同内容，乙方无权提出异议。',
    reason: '合同核心权利义务可被一方单独改变，缺少协商与书面确认程序。',
    impact: '价格、交付或责任可能在履行中被不透明调整，破坏交易预期。',
    suggestion: '所有实质性变更均需双方书面确认，并保留变更记录。',
    suggestedClause: '本合同的任何变更均须经双方协商一致并以书面形式确认后生效。',
  },
  {
    id: 'risk-05', title: '知识产权归属范围过宽', canonical: 'OVERBROAD_IP_OWNERSHIP', level: 'HIGH', clause: '第八条 · 知识产权', confidence: 91,
    evidence: '履约中产生的所有知识产权全部归甲方所有。',
    reason: '未区分背景知识产权、通用工具与本项目新增成果。',
    impact: '乙方既有技术或通用能力可能被无偿转移，影响后续经营。',
    suggestion: '区分既有成果和新增成果，逐项约定所有权、许可范围与费用。',
    suggestedClause: '双方原有知识产权仍归各自所有；本项目新增成果按成果清单约定归属及许可。',
  },
  {
    id: 'risk-06', title: '双方责任安排失衡', canonical: 'ASYMMETRIC_LIABILITY', level: 'HIGH', clause: '第五条 · 赔偿安排', confidence: 92,
    evidence: '乙方承担无限责任，甲方不承担任何责任。',
    reason: '同一条款对双方适用完全不同的责任标准。',
    impact: '责任分配与各方控制能力不匹配，可能导致显失公平争议。',
    suggestion: '按照双方过错、控制范围和实际损失设置对等责任。',
    suggestedClause: '双方分别就其违约行为按过错程度承担相应责任。',
  },
  {
    id: 'risk-07', title: '付款周期显著偏长', canonical: 'LONG_PAYMENT_TERM', level: 'MEDIUM', clause: '第二条 · 付款安排', confidence: 96,
    evidence: '甲方在验收合格后180日内付款。',
    reason: '付款时间距离验收完成较长，且未约定分期或资金占用安排。',
    impact: '可能形成长期应收账款并加重供应方资金压力。',
    suggestion: '结合交付节点缩短账期，或设置分期付款、逾期责任与对账机制。',
    suggestedClause: '付款周期和分期节点由双方结合交付安排与资金计划协商确定。',
  },
  {
    id: 'risk-08', title: '验收标准具有主观性', canonical: 'SUBJECTIVE_ACCEPTANCE', level: 'MEDIUM', clause: '第三条 · 验收标准', confidence: 93,
    evidence: '验收以甲方满意为准，是否通过由甲方自行决定验收。',
    reason: '缺少可验证的数量、功能、质量和时限标准。',
    impact: '验收结论难以复核，付款条件可能被单方延后。',
    suggestion: '在附件中列出可量化指标、测试方法、反馈时限与整改流程。',
    suggestedClause: '双方依据附件列明的技术指标共同验收，并以书面验收记录作为结论。',
  },
  {
    id: 'risk-09', title: '保密范围与期限过宽', canonical: 'OVERBROAD_CONFIDENTIALITY', level: 'MEDIUM', clause: '第九条 · 保密安排', confidence: 90,
    evidence: '乙方须对所有信息永久保密。',
    reason: '未限定保密信息范围、期限以及公开信息和依法披露例外。',
    impact: '乙方可能长期承担边界不清的义务，正常经营和依法披露受限。',
    suggestion: '限定非公开商业信息，约定合理期限并补充常见例外。',
    suggestedClause: '保密义务仅适用于明确标识的非公开信息，合理期限及例外由双方书面约定。',
  },
]

export const elements = [
  ['合同名称', '采购合同（风险样例）', 'AI + 原文'],
  ['合同编号', 'SYN-PURCHASE-RISK-001', '原文'],
  ['合同类型', 'PURCHASE · 采购合同', 'AI 分类 98%'],
  ['甲方', '澄川智造有限公司', '原文'],
  ['乙方', '远岑技术有限公司', '原文'],
  ['合同金额', '人民币 100,000 元', '已归一化'],
  ['签署日期', '2026-09-01', '已归一化'],
  ['履行期限', '2026-09-01 至 2027-08-31', '已归一化'],
  ['付款方式', '银行转账', '原文'],
  ['付款周期', '验收合格后 180 日', '风险关联'],
]

export const standards = [
  { name: '合同主体', status: 'PARTIAL_MATCH', risk: 'MEDIUM', score: 72, actual: '已识别甲乙方名称，未载明统一社会信用代码、地址和授权代表。', standard: '完整列明主体名称、统一社会信用代码、有效地址、授权代表及履约资格。' },
  { name: '付款约定', status: 'DEVIATION', risk: 'MEDIUM', score: 48, actual: '验收合格后 180 日内付款。', standard: '明确付款节点、票据条件、合理账期与逾期责任。' },
  { name: '验收程序', status: 'DEVIATION', risk: 'MEDIUM', score: 36, actual: '以甲方满意为准，由甲方自行决定。', standard: '按附件技术指标验收，约定反馈、整改与复验流程。' },
  { name: '责任上限', status: 'MISSING', risk: 'HIGH', score: 0, actual: '未识别到责任上限条款。', standard: '除法定例外外，累计责任以双方约定的合理上限为限。' },
  { name: '争议解决', status: 'MISSING', risk: 'MEDIUM', score: 0, actual: '未识别到争议解决条款。', standard: '明确协商、诉讼或仲裁路径及管辖地。' },
  { name: '保密义务', status: 'DEVIATION', risk: 'MEDIUM', score: 41, actual: '所有信息永久保密，无例外。', standard: '限定信息范围、合理期限以及公开信息和依法披露例外。' },
  { name: '签署生效', status: 'MATCH', risk: 'LOW', score: 94, actual: '双方授权代表签字，签署日期为 2026-09-01。', standard: '经授权代表签字或盖章后生效并填写签署日期。' },
]

export const documentClauses = [
  { no: '01', title: '标的与期限', text: '履行期限：一年；乙方按附件完成约定交付。' },
  { no: '02', title: '付款安排', text: '付款方式：银行转账；甲方在验收合格后180日内付款。', risk: 'risk-07' },
  { no: '03', title: '验收标准', text: '验收以甲方满意为准，是否通过由甲方自行决定验收。', risk: 'risk-08' },
  { no: '04', title: '违约责任', text: '乙方违约时应支付合同总金额的50%作为违约金。违约金比例：50%。', risk: 'risk-02' },
  { no: '05', title: '赔偿安排', text: '乙方承担无限责任，甲方不承担任何责任。', risk: 'risk-01' },
  { no: '06', title: '合同解除', text: '甲方有权随时单方解除合同且无需补偿乙方。', risk: 'risk-03' },
  { no: '07', title: '合同变更', text: '甲方可单方修改合同内容，乙方无权提出异议。', risk: 'risk-04' },
  { no: '08', title: '知识产权', text: '履约中产生的所有知识产权全部归甲方所有。', risk: 'risk-05' },
  { no: '09', title: '保密安排', text: '乙方须对所有信息永久保密。', risk: 'risk-09' },
]

export const ruleRows = [
  { code: 'UNLIMITED_LIABILITY', name: '赔偿责任未设置上限', category: '责任', level: 'HIGH', source: '规则 + AI', hits: 28, enabled: true },
  { code: 'EXCESSIVE_LIQUIDATED_DAMAGES', name: '固定违约金比例过高', category: '违约', level: 'HIGH', source: '规则引擎', hits: 16, enabled: true },
  { code: 'LONG_PAYMENT_TERM', name: '付款周期显著偏长', category: '付款', level: 'MEDIUM', source: '规则 + AI', hits: 34, enabled: true },
  { code: 'UNILATERAL_MODIFICATION', name: '单方修改合同内容', category: '权利义务', level: 'HIGH', source: '规则 + AI', hits: 11, enabled: true },
  { code: 'OVERBROAD_IP_OWNERSHIP', name: '知识产权归属范围过宽', category: '知识产权', level: 'HIGH', source: 'AI 语义', hits: 9, enabled: true },
  { code: 'OVERBROAD_CONFIDENTIALITY', name: '保密范围与期限过宽', category: '保密', level: 'MEDIUM', source: 'AI 语义', hits: 19, enabled: true },
]

export const standardRows = [
  { code: 'STD_PARTIES', name: '合同主体', scope: '全部合同', required: true, level: 'HIGH', version: 'v2.4', updated: '2026-09-08' },
  { code: 'STD_PAYMENT', name: '付款约定', scope: '采购合同', required: true, level: 'MEDIUM', version: 'v3.1', updated: '2026-09-07' },
  { code: 'STD_ACCEPTANCE', name: '验收程序', scope: '采购合同', required: true, level: 'MEDIUM', version: 'v2.7', updated: '2026-09-05' },
  { code: 'STD_CAP', name: '责任上限', scope: '全部合同', required: true, level: 'HIGH', version: 'v3.0', updated: '2026-09-09' },
  { code: 'STD_DISPUTE', name: '争议解决', scope: '全部合同', required: true, level: 'MEDIUM', version: 'v2.2', updated: '2026-08-28' },
  { code: 'STD_NOTICE', name: '通知送达', scope: '全部合同', required: false, level: 'LOW', version: 'v1.8', updated: '2026-08-24' },
]
