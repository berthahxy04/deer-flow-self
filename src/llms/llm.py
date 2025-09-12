# Copyright (c) 2025 Bytedance Ltd. and/or its affiliates
# SPDX-License-Identifier: MIT

import os
from pathlib import Path
from typing import Any, Dict, get_args

import httpx
from langchain_core.language_models import BaseChatModel
from langchain_deepseek import ChatDeepSeek
from langchain_openai import AzureChatOpenAI, ChatOpenAI

from src.config import load_yaml_config
from src.config.agents import LLMType
from src.llms.providers.dashscope import ChatDashscope

# LLM实例缓存字典，用于避免重复创建相同类型的LLM实例
# 键：LLM类型（LLMType），值：对应的LLM实例（BaseChatModel）
_llm_cache: dict[LLMType, BaseChatModel] = {}


def _get_config_file_path() -> str:
    """
    获取配置文件的绝对路径
    
    该函数计算并返回项目根目录下conf.yaml配置文件的绝对路径。
    使用相对路径计算确保在不同环境下都能正确找到配置文件。
    
    Returns:
        str: conf.yaml配置文件的绝对路径
        
    Note:
        配置文件路径结构：{项目根目录}/conf.yaml
        当前文件位置：{项目根目录}/src/llms/llm.py
    """
    return str((Path(__file__).parent.parent.parent / "conf.yaml").resolve())


def _get_llm_type_config_keys() -> dict[str, str]:
    """
    获取LLM类型到配置键的映射关系
    
    该函数定义了不同LLM类型在配置文件中对应的配置节名称。
    这种映射关系使得系统可以根据LLM类型自动找到对应的配置。
    
    Returns:
        dict[str, str]: LLM类型到配置键的映射字典
            - "reasoning": "REASONING_MODEL" - 推理模型配置
            - "basic": "BASIC_MODEL" - 基础模型配置  
            - "vision": "VISION_MODEL" - 视觉模型配置
            - "code": "CODE_MODEL" - 代码模型配置
            
    Example:
        配置文件中的结构：
        ```yaml
        BASIC_MODEL:
          api_key: "your-api-key"
          base_url: "https://api.openai.com/v1"
          model: "gpt-3.5-turbo"
        
        REASONING_MODEL:
          api_key: "your-api-key"
          base_url: "https://api.deepseek.com"
          model: "deepseek-reasoner"
        ```
    """
    return {
        "reasoning": "REASONING_MODEL",  # 推理模型：用于复杂思考和分析任务
        "basic": "BASIC_MODEL",        # 基础模型：用于一般的文本生成任务
        "vision": "VISION_MODEL",      # 视觉模型：用于图像理解和处理
        "code": "CODE_MODEL",          # 代码模型：专门优化用于代码相关任务
    }


def _get_env_llm_conf(llm_type: str) -> Dict[str, Any]:
    """
    从环境变量中获取LLM配置
    
    该函数扫描所有环境变量，提取指定LLM类型的配置信息。
    环境变量配置的优先级高于配置文件，便于在部署时动态调整配置。
    
    环境变量命名规则：{LLM_TYPE}_MODEL__{配置键}
    例如：
        - BASIC_MODEL__api_key=your-api-key
        - BASIC_MODEL__base_url=https://api.openai.com/v1
        - REASONING_MODEL__model=deepseek-reasoner
        - VISION_MODEL__temperature=0.7
    
    Args:
        llm_type (str): LLM类型名称（如 "basic", "reasoning", "vision", "code"）
        
    Returns:
        Dict[str, Any]: 从环境变量中提取的配置字典
            - 键：配置项名称（转换为小写）
            - 值：配置项值（保持原始字符串格式）
            
    Example:
        环境变量：
            BASIC_MODEL__api_key=sk-1234567890
            BASIC_MODEL__base_url=https://api.openai.com/v1
            BASIC_MODEL__model=gpt-3.5-turbo
            
        调用 _get_env_llm_conf("basic") 返回：
        {
            "api_key": "sk-1234567890",
            "base_url": "https://api.openai.com/v1",
            "model": "gpt-3.5-turbo"
        }
    """
    # 构建环境变量前缀，格式：{LLM_TYPE}_MODEL__
    prefix = f"{llm_type.upper()}_MODEL__"
    conf = {}
    
    # 遍历所有环境变量，提取匹配前缀的配置
    for key, value in os.environ.items():
        if key.startswith(prefix):
            # 移除前缀并转换为小写，作为配置键名
            conf_key = key[len(prefix) :].lower()
            conf[conf_key] = value
            
    return conf


def _create_llm_use_conf(llm_type: LLMType, conf: Dict[str, Any]) -> BaseChatModel:
    """
    根据配置创建LLM实例
    
    该函数是LLM实例创建的核心逻辑，负责：
    1. 解析配置文件和环境变量中的LLM配置
    2. 根据不同的LLM类型选择合适的提供商
    3. 处理SSL验证、重试机制等通用配置
    4. 为特定提供商设置专用参数
    
    Args:
        llm_type (LLMType): LLM类型，支持 'basic', 'reasoning', 'vision', 'code'
        conf (Dict[str, Any]): 从配置文件加载的完整配置字典
        
    Returns:
        BaseChatModel: 根据配置创建的LLM实例，可能是以下类型之一：
            - AzureChatOpenAI: Azure OpenAI服务
            - ChatDashscope: 阿里云通义千问服务
            - ChatDeepSeek: DeepSeek推理模型
            - ChatOpenAI: 标准OpenAI服务或兼容接口
            
    Raises:
        ValueError: 当LLM类型未知、配置无效或配置为空时抛出
    """
    # 获取LLM类型到配置键的映射关系
    llm_type_config_keys = _get_llm_type_config_keys()
    config_key = llm_type_config_keys.get(llm_type)

    # 验证LLM类型是否支持
    if not config_key:
        raise ValueError(f"Unknown LLM type: {llm_type}")

    # 从配置文件中获取对应的LLM配置
    llm_conf = conf.get(config_key, {})
    if not isinstance(llm_conf, dict):
        raise ValueError(f"Invalid LLM configuration for {llm_type}: {llm_conf}")

    # 从环境变量中获取配置，环境变量格式：{LLM_TYPE}_MODEL__{KEY}
    # 例如：BASIC_MODEL__api_key, REASONING_MODEL__base_url
    env_conf = _get_env_llm_conf(llm_type)

    # 合并配置，环境变量优先级更高（便于部署时动态配置）
    merged_conf = {**llm_conf, **env_conf}

    # 确保至少有一些配置可用
    if not merged_conf:
        raise ValueError(f"No configuration found for LLM type: {llm_type}")

    # 设置默认重试次数，用于处理API限流等临时错误
    if "max_retries" not in merged_conf:
        merged_conf["max_retries"] = 3

    # 处理SSL证书验证设置（用于自签名证书或内网部署）
    verify_ssl = merged_conf.pop("verify_ssl", True)

    # 如果禁用SSL验证，创建自定义HTTP客户端
    if not verify_ssl:
        http_client = httpx.Client(verify=False)
        http_async_client = httpx.AsyncClient(verify=False)
        merged_conf["http_client"] = http_client
        merged_conf["http_async_client"] = http_async_client

    # 检查是否使用Azure OpenAI服务
    if "azure_endpoint" in merged_conf or os.getenv("AZURE_OPENAI_ENDPOINT"):
        return AzureChatOpenAI(**merged_conf)

    # 检查是否使用阿里云DashScope服务（通义千问）
    if "base_url" in merged_conf and "dashscope." in merged_conf["base_url"]:
        # 为推理模型启用思维链功能，提升复杂推理能力
        if llm_type == "reasoning":
            merged_conf["extra_body"] = {"enable_thinking": True}
        else:
            merged_conf["extra_body"] = {"enable_thinking": False}
        return ChatDashscope(**merged_conf)

    # 根据LLM类型选择合适的提供商
    if llm_type == "reasoning":
        # DeepSeek专门用于推理任务，需要特殊的api_base参数
        merged_conf["api_base"] = merged_conf.pop("base_url", None)
        return ChatDeepSeek(**merged_conf)
    else:
        # 默认使用OpenAI兼容接口（包括本地Ollama等）
        return ChatOpenAI(**merged_conf)


def get_llm_by_type(llm_type: LLMType) -> BaseChatModel:
    """
    根据类型获取LLM实例（带缓存机制）
    
    这是项目中获取LLM实例的主要入口函数，实现了以下功能：
    1. 缓存机制：避免重复创建相同类型的LLM实例，提升性能
    2. 配置加载：自动从conf.yaml文件加载配置
    3. 实例创建：调用_create_llm_use_conf创建具体的LLM实例
    
    使用示例：
        # 获取推理模型（用于复杂任务）
        reasoning_llm = get_llm_by_type("reasoning")
        
        # 获取基础模型（用于一般任务）
        basic_llm = get_llm_by_type("basic")
        
        # 获取视觉模型（用于图像处理）
        vision_llm = get_llm_by_type("vision")
    
    Args:
        llm_type (LLMType): LLM类型，必须是以下之一：
            - "basic": 基础模型，用于代码生成、文本处理等一般任务
            - "reasoning": 推理模型，用于规划、分析、报告等复杂思考任务
            - "vision": 视觉模型，用于图像理解和处理
            - "code": 代码模型，专门优化用于代码相关任务
            
    Returns:
        BaseChatModel: LLM实例，支持LangChain的标准聊天接口
            - 首次调用时会创建新实例并缓存
            - 后续调用直接返回缓存的实例
            
    Note:
        - 该函数是线程安全的，但不是进程安全的
        - 缓存在进程生命周期内有效
        - 配置文件更改后需要重启进程才能生效
    """
    # 检查缓存中是否已有该类型的LLM实例
    if llm_type in _llm_cache:
        return _llm_cache[llm_type]

    # 加载配置文件（conf.yaml）
    conf = load_yaml_config(_get_config_file_path())
    
    # 创建新的LLM实例
    llm = _create_llm_use_conf(llm_type, conf)
    
    # 将新创建的实例存入缓存
    _llm_cache[llm_type] = llm
    
    return llm


def get_configured_llm_models() -> dict[str, list[str]]:
    """
    获取所有已配置的LLM模型，按类型分组
    
    该函数扫描配置文件和环境变量，收集所有已配置的LLM模型信息。
    主要用于系统状态检查、配置验证和管理界面显示。
    
    功能特点：
    1. 同时检查配置文件和环境变量中的模型配置
    2. 环境变量配置优先级高于配置文件
    3. 异常安全：配置加载失败时返回空字典而不是崩溃
    4. 只返回实际配置了模型名称的LLM类型
    
    Returns:
        dict[str, list[str]]: LLM类型到模型名称列表的映射
            - 键：LLM类型（"basic", "reasoning", "vision", "code"）
            - 值：该类型下配置的模型名称列表
            
    Example:
        返回值示例：
        {
            "basic": ["gpt-3.5-turbo"],
            "reasoning": ["deepseek-reasoner"],
            "vision": ["gpt-4-vision-preview"]
        }
        
    Note:
        - 如果某个LLM类型没有配置模型，则不会出现在返回字典中
        - 配置加载失败时会打印警告信息并返回空字典
        - 该函数不会缓存结果，每次调用都会重新读取配置
    """
    try:
        # 加载YAML配置文件
        conf = load_yaml_config(_get_config_file_path())
        llm_type_config_keys = _get_llm_type_config_keys()

        configured_models: dict[str, list[str]] = {}

        # 遍历所有支持的LLM类型
        for llm_type in get_args(LLMType):
            # 从YAML配置文件中获取配置
            config_key = llm_type_config_keys.get(llm_type, "")
            yaml_conf = conf.get(config_key, {}) if config_key else {}

            # 从环境变量中获取配置
            env_conf = _get_env_llm_conf(llm_type)

            # 合并配置，环境变量优先级更高
            merged_conf = {**yaml_conf, **env_conf}

            # 检查是否配置了模型名称
            model_name = merged_conf.get("model")
            if model_name:
                # 将模型名称添加到对应类型的列表中
                configured_models.setdefault(llm_type, []).append(model_name)

        return configured_models

    except Exception as e:
        # 记录错误并返回空字典，避免破坏应用程序运行
        print(f"Warning: Failed to load LLM configuration: {e}")
        return {}


# 未来可能的扩展：为不同用途预定义特定的LLM实例
# 这样可以避免在代码中重复调用get_llm_by_type函数
# reasoning_llm = get_llm_by_type("reasoning")  # 推理模型实例
# vl_llm = get_llm_by_type("vision")           # 视觉模型实例
