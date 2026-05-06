-- ============================================================================
-- Smart Data Assistant — MySQL 建表脚本
-- 基于 SQLAlchemy ORM 模型定义生成
-- 数据库: smart_data_assistant (utf8mb4)
-- ============================================================================

CREATE DATABASE IF NOT EXISTS `smart_data_assistant`
    DEFAULT CHARACTER SET utf8mb4
    DEFAULT COLLATE utf8mb4_unicode_ci;

USE `smart_data_assistant`;

-- ============================================================================
-- 1. conversations — 会话表
-- ============================================================================
CREATE TABLE IF NOT EXISTS `conversations` (
    `id`         VARCHAR(36)  NOT NULL COMMENT '会话ID（UUID）',
    `user_id`    VARCHAR(64)  NOT NULL COMMENT '关联的用户标识',
    `title`      VARCHAR(255) NULL     COMMENT '会话标题，可由首轮对话生成',
    `status`     ENUM('active', 'archived') NOT NULL DEFAULT 'active' COMMENT '会话状态',
    `created_at` DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at` DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最后更新时间',
    PRIMARY KEY (`id`),
    INDEX `idx_user_status` (`user_id`, `status`),
    INDEX `idx_updated` (`updated_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='会话表：管理用户与系统之间的多轮对话';

-- ============================================================================
-- 2. messages — 消息表
-- ============================================================================
CREATE TABLE IF NOT EXISTS `messages` (
    `id`              VARCHAR(36)  NOT NULL COMMENT '消息ID（UUID）',
    `conversation_id` VARCHAR(36)  NOT NULL COMMENT '所属会话ID',
    `role`            ENUM('user', 'assistant', 'system', 'tool') NOT NULL COMMENT '消息角色',
    `content`         TEXT         NULL     COMMENT '消息文本内容',
    `structured_data` JSON         NULL     COMMENT '结构化数据（表格/图表等）',
    `metadata`        JSON         NULL     COMMENT '附加元数据',
    `created_at`      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    PRIMARY KEY (`id`),
    INDEX `idx_conv_time` (`conversation_id`, `created_at`),
    CONSTRAINT `fk_message_conversation` FOREIGN KEY (`conversation_id`) REFERENCES `conversations` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='消息表：存储会话中的单条消息';

-- ============================================================================
-- 3. api_registry — API注册表
-- ============================================================================
CREATE TABLE IF NOT EXISTS `api_registry` (
    `id`                VARCHAR(64)  NOT NULL COMMENT 'API唯一标识，如 sales_by_product',
    `name`              VARCHAR(128) NOT NULL COMMENT 'API显示名称',
    `description`       TEXT         NOT NULL COMMENT 'API功能的自然语言描述，用于RAG检索',
    `category`          VARCHAR(64)  NULL     COMMENT '分类：sales/inventory/customer/finance',
    `endpoint`          VARCHAR(255) NOT NULL COMMENT '外部API请求地址',
    `input_schema`      JSON         NOT NULL COMMENT '输入参数JSON Schema',
    `output_schema`     JSON         NOT NULL COMMENT '输出字段JSON Schema',
    `example_questions`  JSON         NOT NULL COMMENT '示例用户问题，用于RAG检索匹配',
    `tags`              JSON         NULL     COMMENT '辅助匹配的标签/关键词',
    `status`            ENUM('active', 'disabled') NOT NULL DEFAULT 'active' COMMENT 'API状态',
    `version`           INT          NOT NULL DEFAULT 1 COMMENT '乐观锁版本号',
    `created_at`        DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at`        DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最后更新时间',
    PRIMARY KEY (`id`),
    INDEX `idx_category` (`category`, `status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='API注册表：存储外部API元信息，用于路由匹配和调用';

-- ============================================================================
-- 4. bad_cases — 坏案例记录表
-- ============================================================================
CREATE TABLE IF NOT EXISTS `bad_cases` (
    `id`              VARCHAR(36)  NOT NULL COMMENT '记录ID（UUID）',
    `conversation_id` VARCHAR(36)  NULL     COMMENT '关联会话ID（可能无关联）',
    `user_query`      TEXT         NOT NULL COMMENT '触发失败的原始用户问题',
    `route_layer`     VARCHAR(10)  NULL     COMMENT '失败发生的路由层：rule/rag/llm',
    `matched_api`     VARCHAR(64)  NULL     COMMENT '匹配到的API（可能为空即未匹配）',
    `rag_score`       DECIMAL(5,4) NULL     COMMENT 'RAG检索得分',
    `failure_reason`  VARCHAR(255) NULL     COMMENT '失败原因描述',
    `resolved`        TINYINT(1)   NOT NULL DEFAULT 0 COMMENT '是否已修复：0-未修复，1-已修复',
    `resolved_action` VARCHAR(255) NULL     COMMENT '采取的修复措施',
    `created_at`      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    PRIMARY KEY (`id`),
    INDEX `idx_resolved` (`resolved`, `created_at`),
    INDEX `idx_api` (`matched_api`, `failure_reason`),
    CONSTRAINT `fk_badcase_conversation` FOREIGN KEY (`conversation_id`) REFERENCES `conversations` (`id`),
    CONSTRAINT `fk_badcase_api` FOREIGN KEY (`matched_api`) REFERENCES `api_registry` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='坏案例记录：记录路由失败或回答错误的案例，用于持续优化';
