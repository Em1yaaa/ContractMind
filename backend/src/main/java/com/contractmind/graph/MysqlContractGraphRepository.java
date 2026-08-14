package com.contractmind.graph;

import java.sql.PreparedStatement;
import java.sql.Statement;
import java.util.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.support.GeneratedKeyHolder;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

@Repository
public class MysqlContractGraphRepository implements ContractGraphRepository {
    private final JdbcTemplate jdbc;
    public MysqlContractGraphRepository(JdbcTemplate jdbc) { this.jdbc = jdbc; }

    @Override
    @Transactional
    public void replaceGraph(Long contractId, Long graphVersion, ContractGraph graph) {
        Long auditVersionId = jdbc.queryForObject("""
                SELECT id FROM contract_audit_version
                WHERE contract_id=? AND version_no=? AND status='BUILDING'
                """, Long.class, contractId, graphVersion);
        jdbc.update("DELETE FROM contract_cross_clause_risk WHERE contract_id=? AND audit_version_id=?", contractId, auditVersionId);
        deleteGraphVersion(contractId, graphVersion);
        Long storedVersion = insert("INSERT INTO contract_graph_version(contract_id,audit_version_id,version_no) VALUES(?,?,?)",
                contractId, auditVersionId, graphVersion);
        Map<Long, Long> idMap = new HashMap<>();
        for (ContractGraph.Node node : graph.nodes()) {
            Long id = insert("""
                    INSERT INTO contract_graph_node(graph_version_id,node_key,node_type,node_label,normalized_value,
                    properties_json,paragraph_id,page_number,start_offset,end_offset,bounding_box,confidence,model_name,prompt_version)
                    VALUES(?,?,?,?,?,CAST(? AS JSON),?,?,?,?,CAST(? AS JSON),?,?,?)
                    """, storedVersion, node.nodeCode(), node.nodeType(), node.nodeName(), node.normalizedValue(),
                    jsonOrObject(node.propertiesJson()), node.paragraphId(), node.pageNumber(), node.startOffset(), node.endOffset(),
                    jsonOrNull(node.boundingBox()), node.confidence(), node.modelName(), node.promptVersion());
            idMap.put(node.id(), id);
        }
        for (ContractGraph.Edge edge : graph.edges()) {
            Long source = idMap.get(edge.sourceNodeId()), target = idMap.get(edge.targetNodeId());
            if (source == null || target == null) throw new IllegalArgumentException("Graph edge references an unknown node");
            jdbc.update("""
                    INSERT INTO contract_graph_edge(graph_version_id,source_node_id,target_node_id,edge_type,edge_label,
                    properties_json,reason,paragraph_id,confidence) VALUES(?,?,?,?,?,CAST(? AS JSON),?,?,?)
                    """, storedVersion, source, target, edge.relationType(), edge.relationName(),
                    jsonOrObject(edge.propertiesJson()), edge.reason(), edge.paragraphId(), edge.confidence());
        }
        for (CrossClauseRisk risk : graph.crossClauseRisks()) {
            jdbc.update("""
                    INSERT INTO contract_cross_clause_risk(contract_id,audit_version_id,rule_code,risk_level,
                    description,suggestion,evidence_json) VALUES(?,?,?,?,?,?,CAST(? AS JSON))
                    """, contractId, auditVersionId, risk.ruleCode(), risk.riskLevel(), risk.description(),
                    risk.suggestion(), jsonOrObject(risk.evidenceJson()));
        }
    }

    @Override
    public ContractGraph findByContractId(Long contractId) {
        List<Map<String, Object>> versions = jdbc.queryForList("""
                SELECT gv.id,av.version_no FROM contract_graph_version gv
                JOIN contract_audit_version av ON av.id=gv.audit_version_id
                WHERE gv.contract_id=? AND av.status='SUCCESS' ORDER BY av.version_no DESC LIMIT 1
                """, contractId);
        if (versions.isEmpty()) return null;
        Long graphId = ((Number) versions.get(0).get("id")).longValue();
        Long version = ((Number) versions.get(0).get("version_no")).longValue();
        List<ContractGraph.Node> nodes = jdbc.query("SELECT * FROM contract_graph_node WHERE graph_version_id=? ORDER BY id",
                (r, n) -> new ContractGraph.Node(r.getLong("id"), r.getString("node_key"), r.getString("node_type"),
                        r.getString("node_label"), r.getString("normalized_value"), r.getString("properties_json"),
                        r.getObject("paragraph_id", Long.class), r.getObject("page_number", Integer.class),
                        r.getObject("start_offset", Integer.class), r.getObject("end_offset", Integer.class),
                        r.getString("bounding_box"), r.getDouble("confidence"), r.getString("model_name"),
                        r.getString("prompt_version")), graphId);
        List<ContractGraph.Edge> edges = jdbc.query("SELECT * FROM contract_graph_edge WHERE graph_version_id=? ORDER BY id",
                (r, n) -> new ContractGraph.Edge(r.getLong("id"), r.getLong("source_node_id"), r.getLong("target_node_id"),
                        r.getString("edge_type"), r.getString("edge_label"), r.getString("properties_json"),
                        r.getString("reason"), r.getObject("paragraph_id", Long.class), r.getDouble("confidence")), graphId);
        return new ContractGraph(contractId, version, nodes, edges, findCrossClauseRisks(contractId));
    }

    @Override
    @Transactional
    public void deleteGraphVersion(Long contractId, Long graphVersion) {
        jdbc.update("""
                DELETE gv FROM contract_graph_version gv
                JOIN contract_audit_version av ON av.id=gv.audit_version_id
                WHERE gv.contract_id=? AND av.version_no=? AND av.status<>'SUCCESS'
                """, contractId, graphVersion);
    }

    @Override
    public List<CrossClauseRisk> findCrossClauseRisks(Long contractId) {
        return jdbc.query("""
                SELECT r.* FROM contract_cross_clause_risk r
                JOIN contract_audit_version av ON av.id=r.audit_version_id
                WHERE r.contract_id=? AND av.status='SUCCESS'
                AND av.version_no=(SELECT MAX(version_no) FROM contract_audit_version WHERE contract_id=? AND status='SUCCESS')
                ORDER BY r.id
                """, (r, n) -> new CrossClauseRisk(r.getLong("id"), r.getString("rule_code"), r.getString("risk_level"),
                        r.getString("description"), r.getString("suggestion"), r.getString("evidence_json")), contractId, contractId);
    }

    private Long insert(String sql, Object... args) {
        GeneratedKeyHolder key = new GeneratedKeyHolder();
        jdbc.update(connection -> {
            PreparedStatement statement = connection.prepareStatement(sql, Statement.RETURN_GENERATED_KEYS);
            for (int index = 0; index < args.length; index++) statement.setObject(index + 1, args[index]);
            return statement;
        }, key);
        return Objects.requireNonNull(key.getKey()).longValue();
    }

    private String jsonOrObject(String value) { return value == null || value.isBlank() ? "{}" : value; }
    private String jsonOrNull(String value) { return value == null || value.isBlank() ? null : value; }
}
