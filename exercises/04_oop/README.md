# 04 面向对象

目标：使用 `class`、`dataclass`、枚举、实例方法、类方法、属性和继承表达证据记录。

## 运行

```bash
uv run python exercises/04_oop/practice.py
```

## 重点

- 类把数据和与这些数据紧密相关的行为放在一起。
- `dataclass` 适合内部数据对象；外部不可信数据之后使用 Pydantic。
- `field(default_factory=list)` 避免多个实例共享同一个可变列表。
- `@property` 表达计算得到的只读属性。
- `@classmethod` 提供另一种创建对象的方法。
- 状态变更写成方法，避免任意代码随便修改状态。
- 继承只用于明确的“是一种”关系，不要为了复用几行代码滥用继承。

## 自己再练一下

1. 增加 `reject()` 状态和拒绝原因。
2. 禁止已经批准的记录再次初审。
3. 增加 `GuidelineEvidence` 子类，并添加发布机构字段。

验收：记录必须按 `pending → reviewed → approved` 流转，非法跳转会报错。
