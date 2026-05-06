"""注册市场合同模块的全部6个外部API到API Registry + Milvus。

API 来源: MarketContractController 接口文档
  1. 合同主表查询       POST /api/market/contract/list
  2. 合同产品明细查询   POST /api/market/product/list
  3. 合同+产品关联查询  POST /api/market/contract/detail
  4. 发货记录查询       POST /api/market/delivery/list
  5. 开票查询           POST /api/market/invoice/list
  6. 回款查询           POST /api/market/payment/list

用法:
    cd E:/pythonProject/smart_data_assistant
    uv run python scripts/register_market_apis.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import asyncio

from app.infra.database import get_session
from app.models.api_registry import ApiRegistry
from app.services import api_registry as service
from app.schemas import ApiRegistryCreate


APIS = [
    # ── 1. 合同主表查询 ─────────────────────────────────────────────────────────
    {
        "id": "market_contract_list",
        "name": "合同主表查询",
        "description": (
            "查询市场合同主表（fhd）数据。支持按计划号、合同号、客户合同号、订货方、"
            "用户单位、区域、省份、部门、下达日期范围、合同负责人、销售主管、状态、"
            "是否军品、是否外单、客户等级、归属公司、币种、生产号、联系人、"
            "是否可发货、发货日期范围、是否返修、是否生效等条件组合查询。"
            "返回合同基本信息，包括合同金额、发货金额、本月发货金额、回款金额、"
            "本月回款金额、备抵金额、合同取消金额、预付款、提留收款等财务数据。"
            "适用于查询合同列表、按条件筛选合同、查看合同金额及状态等场景。"
        ),
        "category": "contract",
        "endpoint": "http://localhost:8080/api/market/contract/list",
        "input_schema": {
            "type": "object",
            "required": [],
            "properties": {
                "planNumber": {"type": "integer", "description": "计划号（6位数字）"},
                "contractNumber": {"type": "string", "description": "合同号（模糊匹配）"},
                "customerContractNumber": {"type": "string", "description": "客户合同号（模糊匹配）"},
                "orderer": {"type": "string", "description": "订货方名称（模糊匹配）"},
                "userUnit": {"type": "string", "description": "用户单位（模糊匹配）"},
                "region": {"type": "string", "description": "区域，如 西南/华北/华东"},
                "province": {"type": "string", "description": "省份"},
                "department": {"type": "string", "description": "部门"},
                "startDate": {"type": "string", "description": "下达日期开始（yyyy-MM-dd）"},
                "endDate": {"type": "string", "description": "下达日期结束（yyyy-MM-dd）"},
                "contractResponsiblePerson": {"type": "string", "description": "合同负责人"},
                "salesSupervisor": {"type": "string", "description": "销售主管"},
                "status": {"type": "string", "description": "合同状态，默认 1", "default": "1"},
                "isMilitaryProduct": {"type": "string", "description": "是否军品：是/否"},
                "isExternalOrder": {"type": "string", "description": "是否外单：是/否"},
                "customerLevel": {"type": "string", "description": "客户等级，如 A/B/C"},
                "ownershipCompany": {"type": "string", "description": "归属公司"},
                "currency": {"type": "string", "description": "币种，如 CNY/USD"},
                "productionNumber": {"type": "string", "description": "生产号（模糊匹配）"},
                "contactPerson": {"type": "string", "description": "联系人（模糊匹配）"},
                "isContractShippable": {"type": "string", "description": "本合同是否可以发货：是/否"},
                "shipmentStartDate": {"type": "string", "description": "发货日期开始（yyyy-MM-dd）"},
                "shipmentEndDate": {"type": "string", "description": "发货日期结束（yyyy-MM-dd）"},
                "isReturnRepair": {"type": "string", "description": "是否返修，默认 否", "default": "否"},
                "isContractEffective": {"type": "string", "description": "合同是否生效：是/否"},
            },
        },
        "output_schema": {
            "type": "object",
            "properties": {
                "planNumber": {"type": "integer", "description": "计划号"},
                "contractNumber": {"type": "string", "description": "合同号"},
                "customerContractNumber": {"type": "string", "description": "客户合同号"},
                "orderer": {"type": "string", "description": "订货方"},
                "userUnit": {"type": "string", "description": "用户单位"},
                "contractAmount": {"type": "string", "description": "合同金额"},
                "shipmentAmount": {"type": "number", "description": "发货金额"},
                "currentMonthShipmentAmount": {"type": "number", "description": "本月发货金额"},
                "paymentReceivedAmount": {"type": "number", "description": "回款金额"},
                "currentMonthPaymentReceivedAmount": {"type": "number", "description": "本月回款金额"},
                "reserveAmount": {"type": "number", "description": "备抵金额"},
                "currency": {"type": "string", "description": "币种"},
                "status": {"type": "string", "description": "合同状态"},
                "region": {"type": "string", "description": "区域"},
                "issueDate": {"type": "string", "description": "下达日期"},
                "shipmentDate": {"type": "string", "description": "发货日期"},
                "isMilitaryProduct": {"type": "string", "description": "是否军品"},
                "isContractEffective": {"type": "string", "description": "是否生效"},
            },
        },
        "example_questions": [
            "查询华为的合同列表",
            "2026年西南区域的合同有多少",
            "军品合同的发货金额和回款情况",
            "查询合同负责人王五的所有合同",
            "A类客户的合同金额汇总",
            "本月签了哪些合同",
            "帮我查一下所有生效的合同",
            "外单合同的回款情况",
            "查一下华东区域今年的合同金额",
            "哪些合同可以发货",
        ],
        "tags": ["合同", "fhd", "市场", "合同主表", "合同查询", "contract"],
    },

    # ── 2. 合同产品明细查询 ─────────────────────────────────────────────────────
    {
        "id": "market_product_list",
        "name": "合同产品明细查询",
        "description": (
            "查询市场合同的产品明细数据（fhd1表）。支持按计划号、序号、产品名称、"
            "产品型号、合同号、订货方、执行状态、客户等级、是否军品、是否外单、"
            "区域、省份、下达日期范围、生产号、合同负责人、用户单位等条件组合查询。"
            "返回产品名称、型号、配件、数量、单价、总价、电气参数（频率范围/驻波/"
            "插入损耗/法兰类型/同轴接头/表面处理/涂覆方式）、执行状态、总进度、"
            "当前工序备注、下达日期、计划发货时间等详细信息。"
            "适用于查看合同下的产品明细、按产品名称搜索、查看产品生产进度等场景。"
        ),
        "category": "contract",
        "endpoint": "http://localhost:8080/api/market/product/list",
        "input_schema": {
            "type": "object",
            "required": [],
            "properties": {
                "planNumber": {"type": "integer", "description": "计划号（外键，关联合同主表）"},
                "sequenceNumber": {"type": "integer", "description": "序号（主键）"},
                "productName": {"type": "string", "description": "产品名称（模糊匹配）"},
                "productModel": {"type": "string", "description": "产品型号（模糊匹配）"},
                "contractNumber": {"type": "string", "description": "合同号（模糊匹配）"},
                "orderer": {"type": "string", "description": "订货方（模糊匹配）"},
                "executionStatus": {"type": "string", "description": "执行状态，如 生产中/已完成/未开始"},
                "customerLevel": {"type": "string", "description": "客户等级，如 A/B/C"},
                "isMilitaryProduct": {"type": "string", "description": "是否军品：是/否"},
                "isExternalOrder": {"type": "string", "description": "是否外单：是/否"},
                "region": {"type": "string", "description": "区域"},
                "province": {"type": "string", "description": "省份"},
                "startDate": {"type": "string", "description": "下达日期开始（yyyy-MM-dd）"},
                "endDate": {"type": "string", "description": "下达日期结束（yyyy-MM-dd）"},
                "productionNumber": {"type": "string", "description": "生产号（模糊匹配）"},
                "contractResponsiblePerson": {"type": "string", "description": "合同负责人"},
                "userUnit": {"type": "string", "description": "用户单位（模糊匹配）"},
            },
        },
        "output_schema": {
            "type": "object",
            "properties": {
                "sequenceNumber": {"type": "integer", "description": "序号"},
                "planNumber": {"type": "integer", "description": "计划号"},
                "productionNumber": {"type": "string", "description": "生产号"},
                "productName": {"type": "string", "description": "产品名称"},
                "productModel": {"type": "string", "description": "产品型号"},
                "quantity": {"type": "string", "description": "数量"},
                "unitPrice": {"type": "string", "description": "单价"},
                "totalPrice": {"type": "string", "description": "总价"},
                "contractAmount": {"type": "string", "description": "合同金额"},
                "executionStatus": {"type": "string", "description": "执行状态"},
                "overallProgress": {"type": "string", "description": "总进度"},
                "currentProcessRemarks": {"type": "string", "description": "当前工序备注"},
                "issueDate": {"type": "string", "description": "下达日期"},
                "plannedShipmentTime": {"type": "string", "description": "计划发货时间"},
                "contractNumber": {"type": "string", "description": "合同号"},
                "orderer": {"type": "string", "description": "订货方"},
            },
        },
        "example_questions": [
            "波导器件的生产进度怎么样",
            "计划号250001下面有哪些产品",
            "哪些产品还在生产中",
            "查询BDQ-A01型号的产品明细",
            "华为合同里的产品有哪些",
            "查看已完成发货的产品列表",
            "哪些产品的执行状态是未开始",
            "查一下今年下达的产品明细",
            "西南区域的产品有哪些",
        ],
        "tags": ["产品", "明细", "fhd1", "产品查询", "生产进度", "product"],
    },

    # ── 3. 合同+产品关联查询 ────────────────────────────────────────────────────
    {
        "id": "market_contract_detail",
        "name": "合同与产品关联查询",
        "description": (
            "根据条件查询合同信息并携带其下所有产品明细（fhd + fhd1关联查询）。"
            "支持按计划号、合同号、订货方、产品名称、产品型号、下达日期范围、"
            "生产号、联系人、是否可发货、发货日期范围查询。"
            "返回每条合同的完整信息及其下所有产品明细，包含产品数量、金额、"
            "执行进度、电气参数等。适用于同时查看合同和产品详情、按产品反查合同、"
            "综合分析合同执行情况等场景。"
        ),
        "category": "contract",
        "endpoint": "http://localhost:8080/api/market/contract/detail",
        "input_schema": {
            "type": "object",
            "required": [],
            "properties": {
                "planNumber": {"type": "integer", "description": "计划号（6位数字）"},
                "contractNumber": {"type": "string", "description": "合同号（模糊匹配）"},
                "orderer": {"type": "string", "description": "订货方（模糊匹配）"},
                "productName": {"type": "string", "description": "产品名称（模糊匹配，匹配产品明细表）"},
                "productModel": {"type": "string", "description": "产品型号（模糊匹配，匹配产品明细表）"},
                "startDate": {"type": "string", "description": "下达日期开始（yyyy-MM-dd）"},
                "endDate": {"type": "string", "description": "下达日期结束（yyyy-MM-dd）"},
                "productionNumber": {"type": "string", "description": "生产号"},
                "contactPerson": {"type": "string", "description": "联系人（模糊匹配）"},
                "isContractShippable": {"type": "string", "description": "本合同是否可以发货：是/否"},
                "shipmentStartDate": {"type": "string", "description": "发货日期开始（yyyy-MM-dd）"},
                "shipmentEndDate": {"type": "string", "description": "发货日期结束（yyyy-MM-dd）"},
            },
        },
        "output_schema": {
            "type": "object",
            "properties": {
                "fhdInfo": {
                    "type": "object",
                    "description": "合同基本信息",
                    "properties": {
                        "planNumber": {"type": "integer", "description": "计划号"},
                        "contractNumber": {"type": "string", "description": "合同号"},
                        "orderer": {"type": "string", "description": "订货方"},
                        "contractAmount": {"type": "string", "description": "合同金额"},
                        "shipmentAmount": {"type": "number", "description": "发货金额"},
                        "paymentReceivedAmount": {"type": "number", "description": "回款金额"},
                        "status": {"type": "string", "description": "状态"},
                    },
                },
                "productList": {
                    "type": "array",
                    "description": "产品明细列表",
                    "items": {
                        "type": "object",
                        "properties": {
                            "productName": {"type": "string", "description": "产品名称"},
                            "productModel": {"type": "string", "description": "产品型号"},
                            "quantity": {"type": "string", "description": "数量"},
                            "totalPrice": {"type": "string", "description": "总价"},
                            "executionStatus": {"type": "string", "description": "执行状态"},
                            "overallProgress": {"type": "string", "description": "总进度"},
                        },
                    },
                },
            },
        },
        "example_questions": [
            "查一下包含波导产品的合同详情",
            "合同号HT-2025的合同和产品明细",
            "华为的合同有哪些产品",
            "看看计划号250001的合同和产品",
            "哪些合同里有BDQ-A01型号的产品",
            "帮我看一下这个合同的具体产品明细",
            "查一下可以发货的合同和产品",
            "今年下达的合同和产品明细一起看",
        ],
        "tags": ["合同", "产品", "关联", "fhd+fhd1", "合同详情", "contract detail"],
    },

    # ── 4. 发货记录查询 ─────────────────────────────────────────────────────────
    {
        "id": "market_delivery_list",
        "name": "发货记录查询",
        "description": (
            "查询发货记录（fh_his表）。支持按计划号、发货时间范围、快递公司、"
            "运单号、核验人、发票号等条件查询。"
            "返回发货数量、发货时间、运单号、快递公司、核验信息、物品成本等。"
            "适用于查看发货记录、追踪物流信息、按时间统计发货量等场景。"
            "通过计划号可关联合同主表（fhd）获取合同和客户信息。"
        ),
        "category": "delivery",
        "endpoint": "http://localhost:8080/api/market/delivery/list",
        "input_schema": {
            "type": "object",
            "required": [],
            "properties": {
                "planNo": {"type": "string", "description": "计划号"},
                "myTimeStart": {"type": "string", "description": "发货时间开始（yyyy-MM-dd）"},
                "myTimeEnd": {"type": "string", "description": "发货时间结束（yyyy-MM-dd）"},
                "expressCompany": {"type": "string", "description": "快递公司（模糊匹配）"},
                "waybillNum": {"type": "string", "description": "运单号"},
                "checkUser": {"type": "string", "description": "核验人"},
                "fpNum": {"type": "string", "description": "发票号"},
            },
        },
        "output_schema": {
            "type": "object",
            "properties": {
                "id": {"type": "integer", "description": "ID"},
                "planNo": {"type": "string", "description": "计划号"},
                "myNum": {"type": "number", "description": "发货数量"},
                "myTime": {"type": "string", "description": "发货时间"},
                "waybillNum": {"type": "string", "description": "运单号"},
                "expressCompany": {"type": "string", "description": "快递公司"},
                "checkUser": {"type": "string", "description": "核验人"},
                "checkTime": {"type": "string", "description": "核验时间"},
                "note": {"type": "string", "description": "备注"},
                "fpNum": {"type": "string", "description": "发票号"},
                "itemCost": {"type": "number", "description": "物品成本"},
            },
        },
        "example_questions": [
            "查一下计划号250001的发货记录",
            "本月发了多少货",
            "顺丰快递的发货记录有哪些",
            "运单号SF1234567890的发货详情",
            "今年一季度的发货量",
            "查一下核验人王五的发货记录",
            "帮我看看最近的发货记录",
            "哪些发货记录有发票号",
        ],
        "tags": ["发货", "物流", "fh_his", "发货记录", "delivery", "shipment"],
    },

    # ── 5. 开票查询 ─────────────────────────────────────────────────────────────
    {
        "id": "market_invoice_list",
        "name": "开票查询",
        "description": (
            "查询开票信息（Bill_jhb表）。支持按开票编号、合同名称、开票编号（模糊）、"
            "开票日期范围、票据状态、开票区域、申请人、是否作废等条件查询。"
            "如果传入产品名称或产品型号，则触发JOIN查询返回主表+明细（产品明细、"
            "数量、单价、总金额、本次开票金额等），否则只返回主表信息。"
            "返回开票编号、合同名称、累计已开票额、本次计划开票金额、票据类型、"
            "票据状态、开票日期、付款单位、申请人、税率等。"
            "适用于查询开票记录、按条件筛选票据、统计开票金额等场景。"
        ),
        "category": "invoice",
        "endpoint": "http://localhost:8080/api/market/invoice/list",
        "input_schema": {
            "type": "object",
            "required": [],
            "properties": {
                "billNo": {"type": "integer", "description": "开票编号"},
                "contractName": {"type": "string", "description": "合同名称（模糊匹配）"},
                "invoiceCode": {"type": "string", "description": "开票编号（模糊匹配）"},
                "invoiceDateStart": {"type": "string", "description": "开票日期开始（yyyy-MM-dd）"},
                "invoiceDateEnd": {"type": "string", "description": "开票日期结束（yyyy-MM-dd）"},
                "invoiceStatus": {"type": "string", "description": "票据状态"},
                "invoiceRegion": {"type": "string", "description": "开票区域"},
                "applicant": {"type": "string", "description": "申请人"},
                "isVoid": {"type": "string", "description": "是否作废：是/否"},
                "productName": {"type": "string", "description": "产品名称（模糊匹配，触发JOIN查询明细）"},
                "productModel": {"type": "string", "description": "产品型号（模糊匹配，触发JOIN查询明细）"},
            },
        },
        "output_schema": {
            "type": "object",
            "properties": {
                "id": {"type": "integer", "description": "ID"},
                "billNo": {"type": "integer", "description": "开票编号"},
                "contractName": {"type": "string", "description": "合同名称"},
                "contractCode": {"type": "string", "description": "合同编号"},
                "cumulativeInvoicedAmount": {"type": "string", "description": "累计已开票额"},
                "currentPlanInvoiceAmount": {"type": "string", "description": "本次计划开票金额"},
                "invoiceType": {"type": "string", "description": "票据类型"},
                "invoiceStatus": {"type": "string", "description": "票据状态"},
                "invoiceCode": {"type": "string", "description": "开票编号"},
                "invoiceDate": {"type": "string", "description": "开票日期"},
                "invoiceRegion": {"type": "string", "description": "开票区域"},
                "payerName": {"type": "string", "description": "付款单位名称"},
                "applicant": {"type": "string", "description": "申请人"},
                "taxRate": {"type": "string", "description": "税率"},
                "isVoid": {"type": "string", "description": "是否作废"},
            },
        },
        "example_questions": [
            "查一下最近的开票记录",
            "华为的开票金额有多少",
            "西南区域今年的开票情况",
            "查一下申请人张三的开票记录",
            "哪些票据是作废的",
            "波导产品的开票明细",
            "累计开票额超过50万的合同",
            "本月开了多少票",
            "增值税专用发票的开票记录",
        ],
        "tags": ["开票", "发票", "Bill_jhb", "票据", "invoice", "billing"],
    },

    # ── 6. 回款查询 ─────────────────────────────────────────────────────────────
    {
        "id": "market_payment_list",
        "name": "回款查询",
        "description": (
            "查询回款信息（back_finance表）。支持按回款编号、客户编号、回款时间范围、"
            "回款人、收款人、回款单位、回款方式、票据编号等条件查询。"
            "如果传入总计划号或计划号，则触发JOIN查询返回主表+回款计划明细"
            "（计划回款金额、审核人、审核时间、信息费、包装运费等），否则只返回主表信息。"
            "返回回款编号、客户编号、回款金额、回款时间、收款人、回款单位、币种、"
            "退款金额、剩余金额、回款方式、到期日等。"
            "适用于查询回款记录、统计回款金额、分析回款进度等场景。"
        ),
        "category": "payment",
        "endpoint": "http://localhost:8080/api/market/payment/list",
        "input_schema": {
            "type": "object",
            "required": [],
            "properties": {
                "paymentNo": {"type": "integer", "description": "回款编号"},
                "customerNo": {"type": "integer", "description": "客户编号"},
                "paymentTimeStart": {"type": "string", "description": "回款时间开始（yyyy-MM-dd）"},
                "paymentTimeEnd": {"type": "string", "description": "回款时间结束（yyyy-MM-dd）"},
                "payer": {"type": "string", "description": "回款人"},
                "receiver": {"type": "string", "description": "收款人"},
                "paymentUnit": {"type": "string", "description": "回款单位（模糊匹配）"},
                "paymentMethod": {"type": "string", "description": "回款方式，如 银行转账/承兑汇票"},
                "billNo": {"type": "string", "description": "票据编号"},
                "totalPlanNo": {"type": "string", "description": "总计划号（触发JOIN查询回款计划明细）"},
                "planNo": {"type": "string", "description": "计划号（触发JOIN查询回款计划明细）"},
            },
        },
        "output_schema": {
            "type": "object",
            "properties": {
                "id": {"type": "integer", "description": "ID"},
                "paymentNo": {"type": "integer", "description": "回款编号"},
                "customerNo": {"type": "integer", "description": "客户编号"},
                "paymentAmount": {"type": "number", "description": "回款金额"},
                "payer": {"type": "string", "description": "回款人"},
                "paymentTime": {"type": "string", "description": "回款时间"},
                "receiver": {"type": "string", "description": "收款人"},
                "receiveTime": {"type": "string", "description": "收款时间"},
                "remainingAmount": {"type": "number", "description": "分配剩余金额"},
                "paymentUnit": {"type": "string", "description": "回款单位"},
                "currency": {"type": "string", "description": "币种"},
                "refundAmount": {"type": "number", "description": "退款金额"},
                "paymentMethod": {"type": "string", "description": "回款方式"},
                "dueDate": {"type": "string", "description": "到期日"},
                "billNo": {"type": "string", "description": "票据编号"},
            },
        },
        "example_questions": [
            "查一下华为的回款记录",
            "本月的回款金额有多少",
            "银行转账的回款记录",
            "查一下回款人华为技术有限公司的回款",
            "今年一季度的回款情况",
            "哪些回款还没有分配完",
            "查一下总计划号JH-2025的回款计划",
            "到期日在这个月的回款有哪些",
            "帮我看看最近一笔回款的详细信息",
        ],
        "tags": ["回款", "收款", "back_finance", "财务", "payment", "collection"],
    },
]


async def register_all():
    """注册所有API到MySQL + Milvus。已存在的API会先删除再重新注册。"""
    import app.infra.database as db_mod
    from app.infra.milvus import connect_milvus, disconnect_milvus

    db_mod._ensure_engine()
    connect_milvus()

    try:
        async with db_mod.async_session_factory() as db:
            for api_data in APIS:
                create_req = ApiRegistryCreate(**api_data)
                try:
                    api = await service.create_api(db, create_req)
                    await db.commit()
                    print(f"[OK] {api.id}: {api.name}")
                except ValueError as e:
                    if "already exists" in str(e) or "已存在" in str(e):
                        from sqlalchemy import select
                        result = await db.execute(
                            select(ApiRegistry).where(ApiRegistry.id == api_data["id"])
                        )
                        existing = result.scalar_one_or_none()
                        if existing:
                            await db.delete(existing)
                            await db.flush()
                            api = await service.create_api(db, create_req)
                            await db.commit()
                            print(f"[UPDATE] {api.id}: {api.name} (重新注册)")
                        else:
                            print(f"[SKIP] {api_data['id']}: {e}")
                    else:
                        print(f"[ERROR] {api_data['id']}: {e}")
                except Exception as e:
                    await db.rollback()
                    print(f"[ERROR] {api_data['id']}: {type(e).__name__}: {e}")

    finally:
        disconnect_milvus()

    print(f"\n注册完成，共 {len(APIS)} 个API。")


if __name__ == "__main__":
    asyncio.run(register_all())
