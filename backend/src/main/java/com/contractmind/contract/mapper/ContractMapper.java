package com.contractmind.contract.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.contractmind.contract.entity.ContractEntity;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Update;
import org.apache.ibatis.annotations.Param;

@Mapper
public interface ContractMapper extends BaseMapper<ContractEntity> {
    @Update("UPDATE `contract` SET status='PARSING', updated_at=CURRENT_TIMESTAMP(3) WHERE id=#{id} AND status<>'PARSING'")
    int markParsingIfNotRunning(@Param("id") Long id);
}
