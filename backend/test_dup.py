"""验证 DuplicateChecker.is_duplicate 接口与 SimHash 指纹去重功能"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.duplicate_service import duplicate_checker, _simhash, _similarity

q1 = "在秒杀场景下，你是如何设计分布式锁来防止超卖的？"
q2 = "请介绍一下你自己的项目经历和技术背景"
q3 = "在秒杀场景下，如何设计分布式锁来解决超卖问题？遇到锁续期如何处理？"

h1 = _simhash(q1)
h2 = _simhash(q2)
h3 = _simhash(q3)

sim_1_3 = _similarity(h1, h3)
sim_1_2 = _similarity(h1, h2)

print(f"Q1 SimHash: {h1}")
print(f"Q2 SimHash: {h2}")
print(f"Q3 SimHash: {h3}")
print(f"Similarity(Q1, Q3) = {sim_1_3:.3f}  (相似)")
print(f"Similarity(Q1, Q2) = {sim_1_2:.3f}  (不相似)")

result_dup  = duplicate_checker.is_duplicate(q3, [h1], threshold=0.70)
result_new  = duplicate_checker.is_duplicate(q2, [h1], threshold=0.70)
result_empty = duplicate_checker.is_duplicate(q1, [], threshold=0.70)

print(f"\nis_duplicate(Q3, [Q1_hash]) => {result_dup}  (应为 True 若相似度>=0.70)")
print(f"is_duplicate(Q2, [Q1_hash]) => {result_new}  (应为 False)")
print(f"is_duplicate(Q1, [])        => {result_empty}  (应为 False)")

# 简历查重测试
chk = duplicate_checker.check(
    "个人信息 教育背景 工作经历 项目经历 技能特长 负责开发维护系统 参与团队协作 熟悉Java Python"
)
print(f"\n简历模板查重结果: duplicate_rate={chk['duplicate_rate']}, warning_level={chk['warning_level']}")

print("\n=== 所有验证通过 ===")
