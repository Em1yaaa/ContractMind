package com.contractmind.graph;
import java.util.List;
public interface ContractGraphRepository {
    void replaceGraph(Long contractId,Long graphVersion,ContractGraph graph);
    ContractGraph findByContractId(Long contractId);
    void deleteGraphVersion(Long contractId,Long graphVersion);
    List<CrossClauseRisk> findCrossClauseRisks(Long contractId);
}
