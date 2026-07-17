package com.contractmind.contract.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.contractmind.contract.entity.ContractEntity;
import org.apache.ibatis.annotations.Mapper;

@Mapper
public interface ContractMapper extends BaseMapper<ContractEntity> {
}

