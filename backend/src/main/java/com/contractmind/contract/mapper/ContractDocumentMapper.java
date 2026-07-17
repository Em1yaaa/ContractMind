package com.contractmind.contract.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.contractmind.contract.entity.ContractDocumentEntity;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

@Mapper
public interface ContractDocumentMapper extends BaseMapper<ContractDocumentEntity> {
    @Select("""
            SELECT COUNT(*)
            FROM contract_document d
            INNER JOIN contract c ON c.id = d.contract_id
            WHERE c.owner_user_id = #{ownerUserId} AND d.sha256 = #{sha256}
            """)
    long countByOwnerAndSha256(@Param("ownerUserId") Long ownerUserId, @Param("sha256") String sha256);
}
