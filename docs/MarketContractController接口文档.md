# MarketContractController 接口文档

> **模块：** 市场数据查询（合同、发货、开票、回款）
> **基础路径：** `/api/market`
> **Controller：** `com.hd.global.controller.market.MarketContractController`
> **作者：** chenshijie
> **日期：** 2026/04/29

---

## 一、通用响应结构 `Result<T>`

所有接口统一使用 `Result<T>` 封装响应。

| 字段 | 类型 | 是否必返 | 说明 |
|------|------|----------|------|
| `code` | Integer | 是 | 状态码（成功为200，失败为对应错误码） |
| `message` | String | 是 | 提示信息 |
| `data` | T | 是 | 业务数据（失败时为 null） |
| `timestamp` | Long | 是 | 时间戳（毫秒） |
| `total` | Integer | 否 | 返回数据总条数（仅成功时返回） |
| `fieldDesc` | Map\<String, String\> | 否 | 字段中文描述映射（仅成功时返回） |

### 成功响应示例

```json
{
  "code": 200,
  "message": "查询成功",
  "data": [ ... ],
  "timestamp": 1745836800000,
  "total": 10,
  "fieldDesc": { "planNumber": "计划号", "contractNumber": "合同号", ... }
}
```

### 失败响应示例

```json
{
  "code": 500,
  "message": "查询合同列表失败: 具体错误信息",
  "data": null,
  "timestamp": 1745836800000
}
```

---

## 二、接口1：fhd合同主表查询

- **URL：** `POST /api/market/contract/list`
- **Content-Type：** `application/json`
- **说明：** 支持多条件组合查询fhd合同主表数据，SQL限制最多返回500条记录

### 2.1 入参 `FhdQueryRequest`

| 字段 | 类型 | 匹配方式 | 必填 | 说明 |
|------|------|----------|------|------|
| `planNumber` | Integer | 精确匹配 | 否 | 计划号（6位数字） |
| `contractNumber` | String | 模糊查询 | 否 | 合同号 |
| `customerContractNumber` | String | 模糊查询 | 否 | 客户合同号 |
| `orderer` | String | 模糊查询 | 否 | 订货方 |
| `userUnit` | String | 模糊查询 | 否 | 用户单位 |
| `region` | String | 精确匹配 | 否 | 区域 |
| `province` | String | 精确匹配 | 否 | 省份 |
| `department` | String | 精确匹配 | 否 | 部门 |
| `startDate` | String | 范围查询 | 否 | 下达日期开始（yyyy-MM-dd） |
| `endDate` | String | 范围查询 | 否 | 下达日期结束（yyyy-MM-dd） |
| `contractResponsiblePerson` | String | 精确匹配 | 否 | 合同负责人 |
| `salesSupervisor` | String | 精确匹配 | 否 | 销售主管 |
| `status` | String | 精确匹配 | 否 | 状态（默认值 `"1"`） |
| `isMilitaryProduct` | String | 精确匹配 | 否 | 是否军品 |
| `isExternalOrder` | String | 精确匹配 | 否 | 是否外单 |
| `customerLevel` | String | 精确匹配 | 否 | 客户等级 |
| `ownershipCompany` | String | 精确匹配 | 否 | 归属公司 |
| `currency` | String | 精确匹配 | 否 | 币种 |
| `productionNumber` | String | 模糊查询 | 否 | 生产号 |
| `contactPerson` | String | 模糊查询 | 否 | 联系人 |
| `isContractShippable` | String | 精确匹配 | 否 | 本合同是否可以发货 |
| `shipmentStartDate` | String | 范围查询 | 否 | 发货日期开始（yyyy-MM-dd） |
| `shipmentEndDate` | String | 范围查询 | 否 | 发货日期结束（yyyy-MM-dd） |
| `isReturnRepair` | String | 精确匹配 | 否 | 是否返修（默认值 `"否"`） |
| `isContractEffective` | String | 精确匹配 | 否 | 本合同是否生效 |

### 2.2 出参 `Result<List<FhdInfoVo>>`

`data` 字段为 `FhdInfoVo` 数组，每个元素包含以下字段：

#### 合同标识

| 字段 | 类型 | 说明 |
|------|------|------|
| `planNumber` | Integer | 计划号（6位，主键） |
| `contractNumber` | String | 合同号 |
| `customerContractNumber` | String | 客户合同号 |
| `cisNum` | String | CIS编号 |

#### 客户信息

| 字段 | 类型 | 说明 |
|------|------|------|
| `orderer` | String | 订货方 |
| `userUnit` | String | 用户单位 |
| `contactPerson` | String | 联系人 |
| `contactPhone` | String | 联系电话 |
| `customerLevel` | String | 客户等级 |

#### 金额信息

| 字段 | 类型 | 说明 |
|------|------|------|
| `contractAmount` | String | 合同金额 |
| `shipmentAmount` | Double | 发货金额 |
| `currentMonthShipmentAmount` | Double | 本月发货金额 |
| `paymentReceivedAmount` | Double | 回款金额 |
| `currentMonthPaymentReceivedAmount` | Double | 本月回款金额 |
| `reserveAmount` | Double | 备抵金额 |
| `contractCancelAmount` | Double | 合同取消金额 |
| `currency` | String | 币种 |
| `shipmentPrepayment` | Double | 发货中的预收款 |
| `collectionPrepayment` | Double | 回款中的预收款 |
| `currentMonthRetentionCollection` | Double | 本月提留收款 |
| `retentionCollection` | Double | 提留收款 |
| `revisedReserveAmount` | Double | 修订后备抵金额 |
| `sampleAmount` | String | 样品金额 |
| `postingAmount` | String | 过账金额 |
| `agencyAmount` | String | 代理金额 |
| `warrantyAmount` | String | 质保金金额 |
| `packagingShippingFee` | String | 包装运费 |
| `paymentBeforeDelivery` | String | 款到发货 |

#### 合同状态

| 字段 | 类型 | 说明 |
|------|------|------|
| `status` | String | 状态 |
| `isReturnRepair` | String | 是否返修 |
| `isContractEffective` | String | 本合同是否生效 |
| `isContractShippable` | String | 本合同是否可以发货 |

#### 时间信息

| 字段 | 类型 | 说明 |
|------|------|------|
| `issueDate` | String | 下达日期 |
| `plannedShipmentTime` | String | 计划发货时间 |
| `shipmentDate` | String | 发货日期 |

#### 付款条款

| 字段 | 类型 | 说明 |
|------|------|------|
| `advancePaymentAmount` | String | 预付款数 |
| `prepaymentBeforeShipment` | String | 发货前预付款 |
| `paymentAfterShipment` | String | 发货后收款 |

#### 归属信息

| 字段 | 类型 | 说明 |
|------|------|------|
| `contractResponsiblePerson` | String | 合同负责人 |
| `isMilitaryProduct` | String | 是否军品 |

### 2.3 请求示例

```json
POST /api/market/contract/list
Content-Type: application/json

{
  "orderer": "华为",
  "status": "1",
  "isMilitaryProduct": "是",
  "startDate": "2026-01-01",
  "endDate": "2026-12-31"
}
```

### 2.4 响应示例

```json
{
  "code": 200,
  "message": "查询成功",
  "data": [
    {
      "planNumber": 250001,
      "contractNumber": "HT-2025-001",
      "customerContractNumber": "KH-HT-001",
      "cisNum": "CIS001",
      "orderer": "华为技术有限公司",
      "userUnit": "华为成都研究所",
      "contactPerson": "张三",
      "contactPhone": "13800138000",
      "customerLevel": "A",
      "contractAmount": "100000.00",
      "shipmentAmount": 50000.00,
      "currentMonthShipmentAmount": 10000.00,
      "paymentReceivedAmount": 80000.00,
      "currentMonthPaymentReceivedAmount": 5000.00,
      "reserveAmount": 20000.00,
      "contractCancelAmount": 0.00,
      "currency": "CNY",
      "shipmentPrepayment": 0.00,
      "collectionPrepayment": 0.00,
      "currentMonthRetentionCollection": 0.00,
      "retentionCollection": 0.00,
      "revisedReserveAmount": 20000.00,
      "sampleAmount": "0.00",
      "postingAmount": "0.00",
      "agencyAmount": "0.00",
      "warrantyAmount": "0.00",
      "packagingShippingFee": "0.00",
      "paymentBeforeDelivery": "否",
      "status": "1",
      "isReturnRepair": "否",
      "isContractEffective": "是",
      "isContractShippable": "是",
      "issueDate": "2025-03-01",
      "plannedShipmentTime": "2025-06-30",
      "shipmentDate": "2025-05-15",
      "advancePaymentAmount": "30000",
      "prepaymentBeforeShipment": "20000",
      "paymentAfterShipment": "50000",
      "contractResponsiblePerson": "王五",
      "isMilitaryProduct": "是"
    }
  ],
  "timestamp": 1745836800000,
  "total": 1,
  "fieldDesc": {
    "planNumber": "计划号",
    "contractNumber": "合同号",
    "...": "..."
  }
}
```

---

## 三、接口2：fhd1合同产品明细查询

- **URL：** `POST /api/market/product/list`
- **Content-Type：** `application/json`
- **说明：** 支持多条件组合查询fhd1产品明细数据，SQL限制最多返回500条记录

### 3.1 入参 `Fhd1QueryRequest`

| 字段 | 类型 | 匹配方式 | 必填 | 说明 |
|------|------|----------|------|------|
| `planNumber` | Integer | 精确匹配 | 否 | 计划号（外键，关联fhd.计划号） |
| `sequenceNumber` | Integer | 精确匹配 | 否 | 序号（主键） |
| `productName` | String | 模糊查询 | 否 | 产品名称 |
| `productModel` | String | 模糊查询 | 否 | 产品型号 |
| `contractNumber` | String | 模糊查询 | 否 | 合同号 |
| `orderer` | String | 模糊查询 | 否 | 订货方 |
| `executionStatus` | String | 精确匹配 | 否 | 执行状态 |
| `customerLevel` | String | 精确匹配 | 否 | 客户等级 |
| `isMilitaryProduct` | String | 精确匹配 | 否 | 是否军品 |
| `isExternalOrder` | String | 精确匹配 | 否 | 是否外单 |
| `region` | String | 精确匹配 | 否 | 区域 |
| `province` | String | 精确匹配 | 否 | 省份 |
| `startDate` | String | 范围查询 | 否 | 下达日期开始（yyyy-MM-dd） |
| `endDate` | String | 范围查询 | 否 | 下达日期结束（yyyy-MM-dd） |
| `productionNumber` | String | 模糊查询 | 否 | 生产号 |
| `contractResponsiblePerson` | String | 精确匹配 | 否 | 合同负责人 |
| `userUnit` | String | 模糊查询 | 否 | 用户单位 |

### 3.2 出参 `Result<List<Fhd1InfoVo>>`

`data` 字段为 `Fhd1InfoVo` 数组，每个元素包含以下字段：

#### 标识信息

| 字段 | 类型 | 说明 |
|------|------|------|
| `sequenceNumber` | Integer | 序号（主键） |
| `planNumber` | Integer | 计划号（外键，关联fhd.计划号） |
| `productionNumber` | String | 生产号 |

#### 产品信息

| 字段 | 类型 | 说明 |
|------|------|------|
| `productName` | String | 产品名称 |
| `productModel` | String | 产品型号 |
| `productParts` | String | 产品配件 |
| `userProductName` | String | 用户产品名称 |
| `userProductModel` | String | 用户产品型号 |

#### 数量金额

| 字段 | 类型 | 说明 |
|------|------|------|
| `quantity` | String | 数量 |
| `unitPrice` | String | 单价 |
| `totalPrice` | String | 总价 |
| `contractAmount` | String | 合同金额 |

#### 电气参数

| 字段 | 类型 | 说明 |
|------|------|------|
| `frequencyRange` | String | 频率范围 |
| `standingWave` | String | 驻波 |
| `insertionLoss` | String | 插入损耗 |
| `flangeType` | String | 法兰类型 |
| `coaxialConnector` | String | 同轴接头 |
| `surfaceTreatment` | String | 表面处理 |
| `coatingMethod` | String | 涂覆方式 |

#### 执行进度

| 字段 | 类型 | 说明 |
|------|------|------|
| `executionStatus` | String | 执行状态 |
| `overallProgress` | String | 总进度 |
| `currentProcessRemarks` | String | 当前工序备注 |
| `statusDate` | String | 状态日期 |

#### 时间信息

| 字段 | 类型 | 说明 |
|------|------|------|
| `issueDate` | String | 下达日期 |
| `plannedShipmentTime` | String | 计划发货时间 |
| `shipmentTime` | String | 发货时间 |

#### 合同关联（冗余字段）

| 字段 | 类型 | 说明 |
|------|------|------|
| `contractNumber` | String | 合同号 |
| `orderer` | String | 订货方 |
| `userUnit` | String | 用户单位 |
| `contractResponsiblePerson` | String | 合同负责人 |

#### 分类属性

| 字段 | 类型 | 说明 |
|------|------|------|
| `isMilitaryProduct` | String | 是否军品 |

### 3.3 请求示例

```json
POST /api/market/product/list
Content-Type: application/json

{
  "planNumber": 250001,
  "productName": "波导",
  "executionStatus": "生产中"
}
```

### 3.4 响应示例

```json
{
  "code": 200,
  "message": "查询成功",
  "data": [
    {
      "sequenceNumber": 1,
      "planNumber": 250001,
      "productionNumber": "SC-2025-001",
      "productName": "波导器件A",
      "productModel": "BDQ-A01",
      "productParts": "法兰盘x2",
      "userProductName": "定制波导A",
      "userProductModel": "BDQ-A01-CUSTOM",
      "quantity": "10",
      "unitPrice": "5000.00",
      "totalPrice": "50000.00",
      "contractAmount": "50000.00",
      "frequencyRange": "1-18GHz",
      "standingWave": "≤1.3",
      "insertionLoss": "≤0.5dB",
      "flangeType": "FDP32",
      "coaxialConnector": "SMA",
      "surfaceTreatment": "镀银",
      "coatingMethod": "电镀",
      "executionStatus": "生产中",
      "overallProgress": "60%",
      "currentProcessRemarks": "正在装配",
      "statusDate": "2025-05-10",
      "issueDate": "2025-03-01",
      "plannedShipmentTime": "2025-06-30",
      "shipmentTime": null,
      "contractNumber": "HT-2025-001",
      "orderer": "华为技术有限公司",
      "userUnit": "华为成都研究所",
      "contractResponsiblePerson": "王五",
      "isMilitaryProduct": "是"
    }
  ],
  "timestamp": 1745836800000,
  "total": 1,
  "fieldDesc": {
    "sequenceNumber": "序号",
    "planNumber": "计划号",
    "...": "..."
  }
}
```

---

## 四、接口3：fhd与fhd1关联查询（合同+产品明细）

- **URL：** `POST /api/market/contract/detail`
- **Content-Type：** `application/json`
- **说明：** 根据条件查询合同信息，并携带其下所有产品明细。先查fhd主表（最多500条合同），再为每条合同关联查出其下所有产品明细。

### 4.1 入参 `FhdJoinQueryRequest`

| 字段 | 类型 | 匹配方式 | 必填 | 说明 |
|------|------|----------|------|------|
| `planNumber` | Integer | 精确匹配 | 否 | 计划号（6位数字） |
| `contractNumber` | String | 模糊查询 | 否 | 合同号 |
| `orderer` | String | 模糊查询 | 否 | 订货方 |
| `productName` | String | 模糊查询 | 否 | 产品名称（匹配fhd1表） |
| `productModel` | String | 模糊查询 | 否 | 产品型号（匹配fhd1表） |
| `startDate` | String | 范围查询 | 否 | 下达日期开始（yyyy-MM-dd） |
| `endDate` | String | 范围查询 | 否 | 下达日期结束（yyyy-MM-dd） |
| `productionNumber` | String | 精确匹配 | 否 | 生产号 |
| `contactPerson` | String | 模糊查询 | 否 | 联系人 |
| `isContractShippable` | String | 精确匹配 | 否 | 本合同是否可以发货 |
| `shipmentStartDate` | String | 范围查询 | 否 | 发货日期开始（yyyy-MM-dd） |
| `shipmentEndDate` | String | 范围查询 | 否 | 发货日期结束（yyyy-MM-dd） |

> 注意：`productName` 和 `productModel` 是对 fhd1（产品明细表）的筛选条件，用于通过产品维度反查关联合同。

### 4.2 出参 `Result<List<FhdContractDetailVo>>`

`data` 字段为 `FhdContractDetailVo` 数组，每个元素是一个嵌套结构：

| 字段 | 类型 | 说明 |
|------|------|------|
| `fhdInfo` | FhdInfoVo | 合同基本信息（完整字段见 **2.2 FhdInfoVo** 章节） |
| `productList` | List\<Fhd1InfoVo\> | 该合同下的所有产品明细（完整字段见 **3.2 Fhd1InfoVo** 章节） |

### 4.3 请求示例

```json
POST /api/market/contract/detail
Content-Type: application/json

{
  "contractNumber": "HT-2025",
  "productName": "波导"
}
```

### 4.4 响应示例

```json
{
  "code": 200,
  "message": "查询成功",
  "data": [
    {
      "fhdInfo": {
        "planNumber": 250001,
        "contractNumber": "HT-2025-001",
        "customerContractNumber": "KH-HT-001",
        "cisNum": "CIS001",
        "orderer": "华为技术有限公司",
        "userUnit": "华为成都研究所",
        "contactPerson": "张三",
        "contactPhone": "13800138000",
        "customerLevel": "A",
        "contractAmount": "100000.00",
        "shipmentAmount": 50000.00,
        "currentMonthShipmentAmount": 10000.00,
        "paymentReceivedAmount": 80000.00,
        "currentMonthPaymentReceivedAmount": 5000.00,
        "reserveAmount": 20000.00,
        "contractCancelAmount": 0.00,
        "currency": "CNY",
        "shipmentPrepayment": 0.00,
        "collectionPrepayment": 0.00,
        "currentMonthRetentionCollection": 0.00,
        "retentionCollection": 0.00,
        "revisedReserveAmount": 20000.00,
        "sampleAmount": "0.00",
        "postingAmount": "0.00",
        "agencyAmount": "0.00",
        "warrantyAmount": "0.00",
        "packagingShippingFee": "0.00",
        "paymentBeforeDelivery": "否",
        "status": "1",
        "isReturnRepair": "否",
        "isContractEffective": "是",
        "isContractShippable": "是",
        "issueDate": "2025-03-01",
        "plannedShipmentTime": "2025-06-30",
        "shipmentDate": "2025-05-15",
        "advancePaymentAmount": "30000",
        "prepaymentBeforeShipment": "20000",
        "paymentAfterShipment": "50000",
        "contractResponsiblePerson": "王五",
        "isMilitaryProduct": "是"
      },
      "productList": [
        {
          "sequenceNumber": 1,
          "planNumber": 250001,
          "productionNumber": "SC-2025-001",
          "productName": "波导器件A",
          "productModel": "BDQ-A01",
          "productParts": "法兰盘x2",
          "userProductName": "定制波导A",
          "userProductModel": "BDQ-A01-CUSTOM",
          "quantity": "10",
          "unitPrice": "5000.00",
          "totalPrice": "50000.00",
          "contractAmount": "50000.00",
          "frequencyRange": "1-18GHz",
          "standingWave": "≤1.3",
          "insertionLoss": "≤0.5dB",
          "flangeType": "FDP32",
          "coaxialConnector": "SMA",
          "surfaceTreatment": "镀银",
          "coatingMethod": "电镀",
          "executionStatus": "生产中",
          "overallProgress": "60%",
          "currentProcessRemarks": "正在装配",
          "statusDate": "2025-05-10",
          "issueDate": "2025-03-01",
          "plannedShipmentTime": "2025-06-30",
          "shipmentTime": null,
          "contractNumber": "HT-2025-001",
          "orderer": "华为技术有限公司",
          "userUnit": "华为成都研究所",
          "contractResponsiblePerson": "王五",
          "isMilitaryProduct": "是"
        },
        {
          "sequenceNumber": 2,
          "planNumber": 250001,
          "productionNumber": "SC-2025-002",
          "productName": "波导器件B",
          "productModel": "BDQ-B02",
          "productParts": "连接器x1",
          "userProductName": "定制波导B",
          "userProductModel": "BDQ-B02-CUSTOM",
          "quantity": "20",
          "unitPrice": "2500.00",
          "totalPrice": "50000.00",
          "contractAmount": "50000.00",
          "frequencyRange": "2-8GHz",
          "standingWave": "≤1.2",
          "insertionLoss": "≤0.3dB",
          "flangeType": "FDP22",
          "coaxialConnector": "N型",
          "surfaceTreatment": "镀金",
          "coatingMethod": "电镀",
          "executionStatus": "已完成",
          "overallProgress": "100%",
          "currentProcessRemarks": "已入库",
          "statusDate": "2025-05-12",
          "issueDate": "2025-03-01",
          "plannedShipmentTime": "2025-06-30",
          "shipmentTime": "2025-05-15",
          "contractNumber": "HT-2025-001",
          "orderer": "华为技术有限公司",
          "userUnit": "华为成都研究所",
          "contractResponsiblePerson": "王五",
          "isMilitaryProduct": "是"
        }
      ]
    }
  ],
  "timestamp": 1745836800000,
  "total": 1,
  "fieldDesc": {
    "fhdInfo": "合同基本信息",
    "productList": "产品明细列表"
  }
}
```

---

## 五、接口4：发货记录查询

- **URL：** `POST /api/market/delivery/list`
- **Content-Type：** `application/json`
- **说明：** 查询发货记录（`fh_his` 表），SQL限制最多返回500条记录

### 5.1 入参 `DeliveryQueryRequest`

| 字段 | 类型 | 匹配方式 | 必填 | 说明 |
|------|------|----------|------|------|
| `planNo` | String | 精确匹配 | 否 | 计划号 |
| `myTimeStart` | String | 范围查询 | 否 | 发货时间开始（yyyy-MM-dd） |
| `myTimeEnd` | String | 范围查询 | 否 | 发货时间结束（yyyy-MM-dd） |
| `expressCompany` | String | 模糊查询 | 否 | 快递公司 |
| `waybillNum` | String | 精确匹配 | 否 | 运单号 |
| `checkUser` | String | 精确匹配 | 否 | 核验人 |
| `fpNum` | String | 精确匹配 | 否 | 发票号 |

### 5.2 出参 `Result<List<DeliveryInfoVo>>`

`data` 字段为 `DeliveryInfoVo` 数组，每个元素包含以下字段：

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | Integer | ID |
| `planNo` | String | 计划号 |
| `myNum` | Double | 发货数量 |
| `myTime` | String | 发货时间 |
| `addUser` | String | 添加人 |
| `updateTime` | String | 更新时间 |
| `updateUser` | String | 更新人 |
| `waybillNum` | String | 运单号 |
| `expressCompany` | String | 快递公司 |
| `waybillKey` | Integer | 运单Key |
| `checkNum` | String | 核验号 |
| `checkUser` | String | 核验人 |
| `checkTime` | String | 核验时间 |
| `note` | String | 备注 |
| `fpNum` | String | 发票号 |
| `itemCost` | Double | 物品成本 |

### 5.3 请求示例

```json
POST /api/market/delivery/list
Content-Type: application/json

{
  "planNo": "250001",
  "myTimeStart": "2026-01-01",
  "myTimeEnd": "2026-12-31"
}
```

### 5.4 响应示例

```json
{
  "code": 200,
  "message": "查询成功",
  "data": [
    {
      "id": 1,
      "planNo": "250001",
      "myNum": 5.0,
      "myTime": "2026-03-15",
      "addUser": "李四",
      "updateTime": "2026-03-15",
      "updateUser": "李四",
      "waybillNum": "SF1234567890",
      "expressCompany": "顺丰速运",
      "waybillKey": 1001,
      "checkNum": "HY001",
      "checkUser": "王五",
      "checkTime": "2026-03-16",
      "note": "正常发货",
      "fpNum": "FP20260315001",
      "itemCost": 25000.00
    }
  ],
  "timestamp": 1745836800000,
  "total": 1,
  "fieldDesc": {
    "id": "ID",
    "planNo": "计划号",
    "...": "..."
  }
}
```

---

## 六、接口5：开票查询（动态）

- **URL：** `POST /api/market/invoice/list`
- **Content-Type：** `application/json`
- **说明：** 查询开票信息，具有动态返回行为。SQL限制最多返回500条记录。
  - **无子表条件时**：只返回主表信息（`Bill_jhb`），`fieldDesc` 使用 `INVOICE_FIELD_DESC`
  - **有子表条件时**（传入 `productName` 或 `productModel`）：返回主表+明细 JOIN 平铺信息，`fieldDesc` 使用 `INVOICE_JOIN_FIELD_DESC`

### 6.1 入参 `InvoiceQueryRequest`

| 字段 | 类型 | 匹配方式 | 必填 | 说明 |
|------|------|----------|------|------|
| `billNo` | Integer | 精确匹配 | 否 | 开票编号 |
| `contractName` | String | 模糊查询 | 否 | 合同名称 |
| `invoiceCode` | String | 模糊查询 | 否 | 开票编号（模糊） |
| `invoiceDateStart` | String | 范围查询 | 否 | 开票日期开始（yyyy-MM-dd） |
| `invoiceDateEnd` | String | 范围查询 | 否 | 开票日期结束（yyyy-MM-dd） |
| `invoiceStatus` | String | 精确匹配 | 否 | 票据状态 |
| `invoiceRegion` | String | 精确匹配 | 否 | 开票区域 |
| `applicant` | String | 精确匹配 | 否 | 申请人 |
| `isVoid` | String | 精确匹配 | 否 | 是否作废 |
| `productName` | String | 模糊查询 | 否 | 产品名称（匹配Bill_jh表，触发JOIN查询） |
| `productModel` | String | 模糊查询 | 否 | 产品型号（匹配Bill_jh表，触发JOIN查询） |

### 6.2 出参 `Result<List<InvoiceInfoVo>>`

> 响应类型声明为 `InvoiceInfoVo`，实际运行时根据查询模式返回 `InvoiceInfoVo` 或 `InvoiceJoinVo`（继承自 `InvoiceInfoVo`）。

#### 主表字段 `InvoiceInfoVo`（始终返回）

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | Integer | ID |
| `billNo` | Integer | 开票编号 |
| `contractName` | String | 合同名称 |
| `contractCode` | String | 合同编号 |
| `productionPlanNo` | String | 生产计划号 |
| `cumulativeInvoicedAmount` | String | 累计已开票额 |
| `currentPlanInvoiceAmount` | String | 本次计划开票金额 |
| `invoiceType` | String | 票据类型 |
| `invoiceStatus` | String | 票据状态 |
| `invoiceCode` | String | 开票编号 |
| `invoiceDate` | String | 开票日期 |
| `invoiceRegion` | String | 开票区域 |
| `payerName` | String | 付款单位名称 |
| `applicant` | String | 申请人 |
| `applicationTime` | String | 申请时间 |
| `taxRate` | String | 税率 |
| `isVoid` | String | 是否作废 |
| `ownershipCompany` | String | 所有权公司 |

#### 明细扩展字段 `InvoiceJoinVo`（仅传入 productName/productModel 时返回）

继承上述所有主表字段，并额外包含：

| 字段 | 类型 | 说明 |
|------|------|------|
| `jhId` | Integer | 明细ID（Bill_jh.ID） |
| `jhProductName` | String | 产品名称 |
| `jhProductModel` | String | 产品型号 |
| `jhQuantity` | String | 数量 |
| `jhUnitPrice` | String | 单价 |
| `jhTotalAmount` | String | 总金额 |
| `jhCurrentInvoiceAmount` | String | 本次开票金额 |
| `jhIsVoid` | Integer | 明细作废 |

### 6.3 请求示例（仅主表）

```json
POST /api/market/invoice/list
Content-Type: application/json

{
  "invoiceStatus": "正常",
  "applicant": "张三"
}
```

### 6.4 请求示例（含明细JOIN）

```json
POST /api/market/invoice/list
Content-Type: application/json

{
  "contractName": "波导",
  "productName": "波导器件"
}
```

### 6.5 响应示例（仅主表）

```json
{
  "code": 200,
  "message": "查询成功",
  "data": [
    {
      "id": 1,
      "billNo": 10001,
      "contractName": "波导器件采购合同",
      "contractCode": "HT-2025-001",
      "productionPlanNo": "JH-2025-001",
      "cumulativeInvoicedAmount": "80000.00",
      "currentPlanInvoiceAmount": "50000.00",
      "invoiceType": "增值税专用发票",
      "invoiceStatus": "正常",
      "invoiceCode": "INV-20250301",
      "invoiceDate": "2025-03-15",
      "invoiceRegion": "西南",
      "payerName": "华为技术有限公司",
      "applicant": "张三",
      "applicationTime": "2025-03-10",
      "taxRate": "13%",
      "isVoid": "否",
      "ownershipCompany": "XX公司"
    }
  ],
  "timestamp": 1745836800000,
  "total": 1,
  "fieldDesc": {
    "id": "ID",
    "billNo": "开票编号",
    "...": "..."
  }
}
```

### 6.6 响应示例（含明细JOIN）

```json
{
  "code": 200,
  "message": "查询成功",
  "data": [
    {
      "id": 1,
      "billNo": 10001,
      "contractName": "波导器件采购合同",
      "contractCode": "HT-2025-001",
      "productionPlanNo": "JH-2025-001",
      "cumulativeInvoicedAmount": "80000.00",
      "currentPlanInvoiceAmount": "50000.00",
      "invoiceType": "增值税专用发票",
      "invoiceStatus": "正常",
      "invoiceCode": "INV-20250301",
      "invoiceDate": "2025-03-15",
      "invoiceRegion": "西南",
      "payerName": "华为技术有限公司",
      "applicant": "张三",
      "applicationTime": "2025-03-10",
      "taxRate": "13%",
      "isVoid": "否",
      "ownershipCompany": "XX公司",
      "jhId": 1,
      "jhProductName": "波导器件A",
      "jhProductModel": "BDQ-A01",
      "jhQuantity": "10",
      "jhUnitPrice": "5000.00",
      "jhTotalAmount": "50000.00",
      "jhCurrentInvoiceAmount": "25000.00",
      "jhIsVoid": 0
    }
  ],
  "timestamp": 1745836800000,
  "total": 1,
  "fieldDesc": {
    "id": "ID",
    "billNo": "开票编号",
    "jhProductName": "产品名称",
    "...": "..."
  }
}
```

---

## 七、接口6：回款查询（动态）

- **URL：** `POST /api/market/payment/list`
- **Content-Type：** `application/json`
- **说明：** 查询回款信息，具有动态返回行为。SQL限制最多返回500条记录。
  - **无子表条件时**：只返回主表信息（`back_finance`），`fieldDesc` 使用 `PAYMENT_FIELD_DESC`
  - **有子表条件时**（传入 `totalPlanNo` 或 `planNo`）：返回主表+计划 JOIN 平铺信息，`fieldDesc` 使用 `PAYMENT_JOIN_FIELD_DESC`

### 7.1 入参 `PaymentQueryRequest`

| 字段 | 类型 | 匹配方式 | 必填 | 说明 |
|------|------|----------|------|------|
| `paymentNo` | Integer | 精确匹配 | 否 | 回款编号 |
| `customerNo` | Integer | 精确匹配 | 否 | 客户编号 |
| `paymentTimeStart` | String | 范围查询 | 否 | 回款时间开始（yyyy-MM-dd） |
| `paymentTimeEnd` | String | 范围查询 | 否 | 回款时间结束（yyyy-MM-dd） |
| `payer` | String | 精确匹配 | 否 | 回款人 |
| `receiver` | String | 精确匹配 | 否 | 收款人 |
| `paymentUnit` | String | 模糊查询 | 否 | 回款单位 |
| `paymentMethod` | String | 精确匹配 | 否 | 回款方式 |
| `billNo` | String | 精确匹配 | 否 | 票据编号 |
| `totalPlanNo` | String | 精确匹配 | 否 | 总计划号（匹配back_jhb表，触发JOIN查询） |
| `planNo` | String | 精确匹配 | 否 | 计划号（匹配back_jhb表，触发JOIN查询） |

### 7.2 出参 `Result<List<PaymentInfoVo>>`

> 响应类型声明为 `PaymentInfoVo`，实际运行时根据查询模式返回 `PaymentInfoVo` 或 `PaymentJoinVo`（继承自 `PaymentInfoVo`）。

#### 主表字段 `PaymentInfoVo`（始终返回）

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | Integer | ID |
| `paymentNo` | Integer | 回款编号 |
| `customerNo` | Integer | 客户编号 |
| `paymentAmount` | Double | 回款金额 |
| `payer` | String | 回款人 |
| `paymentTime` | String | 回款时间 |
| `receiver` | String | 收款人 |
| `receiveTime` | String | 收款时间 |
| `recorder` | String | 记录人 |
| `recordTime` | String | 记录时间 |
| `remainingAmount` | Double | 分配剩余金额 |
| `paymentUnit` | String | 回款单位 |
| `currency` | String | 币种 |
| `refundAmount` | Double | 退款金额 |
| `prepayment` | String | 预回款 |
| `ownershipCompany` | String | 所有权公司 |
| `paymentMethod` | String | 回款方式 |
| `dueDate` | String | 到期日 |
| `billNo` | String | 票据编号 |

#### 计划扩展字段 `PaymentJoinVo`（仅传入 totalPlanNo/planNo 时返回）

继承上述所有主表字段，并额外包含：

| 字段 | 类型 | 说明 |
|------|------|------|
| `planId` | Integer | 计划ID（back_jhb.ID） |
| `planTotalPlanNo` | String | 总计划号 |
| `planNo` | String | 计划号 |
| `planPaymentAmount` | Double | 计划回款金额 |
| `reviewer` | String | 审核人 |
| `reviewTime` | String | 审核时间 |
| `planInfoFee` | Double | 信息费 |
| `planPackagingShippingFee` | Double | 包装运费 |
| `planRemainingAmount` | Double | 计划分配剩余金额 |
| `planPrepayment` | Integer | 预收款 |

### 7.3 请求示例（仅主表）

```json
POST /api/market/payment/list
Content-Type: application/json

{
  "paymentUnit": "华为",
  "paymentMethod": "银行转账"
}
```

### 7.4 请求示例（含计划JOIN）

```json
POST /api/market/payment/list
Content-Type: application/json

{
  "totalPlanNo": "JH-2025",
  "payer": "华为技术有限公司"
}
```

### 7.5 响应示例（仅主表）

```json
{
  "code": 200,
  "message": "查询成功",
  "data": [
    {
      "id": 1,
      "paymentNo": 20001,
      "customerNo": 1001,
      "paymentAmount": 80000.00,
      "payer": "华为技术有限公司",
      "paymentTime": "2026-03-20",
      "receiver": "财务部",
      "receiveTime": "2026-03-21",
      "recorder": "李四",
      "recordTime": "2026-03-21",
      "remainingAmount": 0.00,
      "paymentUnit": "华为技术有限公司",
      "currency": "CNY",
      "refundAmount": 0.00,
      "prepayment": "否",
      "ownershipCompany": "XX公司",
      "paymentMethod": "银行转账",
      "dueDate": "2026-06-30",
      "billNo": "PJ20260320001"
    }
  ],
  "timestamp": 1745836800000,
  "total": 1,
  "fieldDesc": {
    "id": "ID",
    "paymentNo": "回款编号",
    "...": "..."
  }
}
```

### 7.6 响应示例（含计划JOIN）

```json
{
  "code": 200,
  "message": "查询成功",
  "data": [
    {
      "id": 1,
      "paymentNo": 20001,
      "customerNo": 1001,
      "paymentAmount": 80000.00,
      "payer": "华为技术有限公司",
      "paymentTime": "2026-03-20",
      "receiver": "财务部",
      "receiveTime": "2026-03-21",
      "recorder": "李四",
      "recordTime": "2026-03-21",
      "remainingAmount": 0.00,
      "paymentUnit": "华为技术有限公司",
      "currency": "CNY",
      "refundAmount": 0.00,
      "prepayment": "否",
      "ownershipCompany": "XX公司",
      "paymentMethod": "银行转账",
      "dueDate": "2026-06-30",
      "billNo": "PJ20260320001",
      "planId": 1,
      "planTotalPlanNo": "JH-2025-001",
      "planNo": "250001",
      "planPaymentAmount": 50000.00,
      "reviewer": "赵六",
      "reviewTime": "2026-03-22",
      "planInfoFee": 500.00,
      "planPackagingShippingFee": 200.00,
      "planRemainingAmount": 0.00,
      "planPrepayment": 0
    }
  ],
  "timestamp": 1745836800000,
  "total": 1,
  "fieldDesc": {
    "id": "ID",
    "paymentNo": "回款编号",
    "planTotalPlanNo": "总计划号",
    "...": "..."
  }
}
```

---

## 八、数据关系说明

```
fhd（合同主表）                fhd1（产品明细表）
┌──────────────────┐          ┌──────────────────────┐
│ planNumber (PK)  │◄────────┤ planNumber  (FK)     │
│ contractNumber   │          │ sequenceNumber (PK)  │
│ orderer          │          │ productName          │
│ contractAmount   │          │ productModel         │
│ ...              │          │ quantity / unitPrice │
│                  │          │ executionStatus      │
│                  │          │ ...                  │
└──────────────────┘          └──────────────────────┘
    1 : N 关系（一份合同包含多条产品明细）

Bill_jhb（开票主表）           Bill_jh（开票明细表）
┌──────────────────┐          ┌──────────────────────┐
│ billNo (PK)      │◄────────┤ Bill_No  (FK)        │
│ contractName     │          │ ID (PK)              │
│ invoiceStatus    │          │ 产品名称              │
│ ...              │          │ 产品型号              │
│                  │          │ 数量 / 单价           │
│                  │          │ ...                  │
└──────────────────┘          └──────────────────────┘
    1 : N 关系（一份开票记录包含多条产品明细）

back_finance（回款主表）       back_jhb（回款计划表）
┌──────────────────┐          ┌──────────────────────┐
│ ID (PK)          │          │ ID (PK)              │
│ 回款编号          │◄────────┤ 回款编号  (FK)       │
│ 回款金额          │          │ 总计划号              │
│ 回款人            │          │ 计划号               │
│ ...              │          │ 回款金额              │
│                  │          │ ...                  │
└──────────────────┘          └──────────────────────┘
    1 : N 关系（一条回款记录对应多条回款计划）

fh_his（发货记录表） ——独立表，通过 planNo 与 fhd 关联
```

- **fhd**：合同主表，主键为 `planNumber`（计划号）
- **fhd1**：产品明细表，主键为 `(planNumber, sequenceNumber)`，外键 `planNumber` 关联fhd主表
- **Bill_jhb**：开票主表，主键为 `billNo`
- **Bill_jh**：开票明细表，外键 `Bill_No` 关联Bill_jhb主表
- **back_finance**：回款财务主表，主键为 `ID`
- **back_jhb**：回款计划表，外键 `回款编号` 关联back_finance主表
- **fh_his**：发货历史记录表，通过 `planNo` 逻辑关联fhd

---

## 九、补充说明

1. **请求方式：** 六个接口均为 `POST` + `JSON Body`，Content-Type 为 `application/json`
2. **参数可选：** 所有入参字段均为可选，传空或不传则不作为筛选条件；多条件之间为 AND 关系
3. **查询上限：** SQL 层面限制单次最多返回 **500条** 记录
4. **模糊查询：** 标注为"模糊查询"的字段使用 `LIKE '%value%'` 匹配；"精确匹配"的字段使用 `=` 匹配
5. **字段描述：** 成功响应中的 `fieldDesc` 会携带返回字段的中文映射，方便前端展示列名
6. **错误处理：** 接口使用 `try-catch` 统一捕获异常，失败时返回 `code` 非200及错误信息
7. **动态返回：** 接口5（开票）和接口6（回款）具有动态返回行为，根据是否传入子表筛选条件自动切换返回的数据结构和字段描述
