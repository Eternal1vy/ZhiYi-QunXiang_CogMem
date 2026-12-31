# 社会影响实验判据

以相同种子、相同轮次配对。mean_belief 和 control_belief 为实验组、对照组的平均有符号立场。paired_delta 为前者减后者的配对均值。wins 统计差值大于 1e−10 的种子数，ties 统计绝对差值不超过 1e−10 的种子数。负差符合部分实验的预期，wins 不代表模型质量。

| 对比 | 预期符号 | 解释 |
|---|---|---|
| majority − disabled | 正 | 8 人支持与关闭社会影响 |
| split − disabled | 零 | 平票与关闭社会影响 |
| weak − split | 正 | 6 人支持达到门槛 |
| majority − weak | 正 | 8 人支持相对 6 人支持 |
| reverse − split | 负 | 8 人反对拉低立场 |
| confident − majority | 负 | 高置信度减小向上移动 |
| negative − negative_off | 正 | 相同负面刺激，有无情绪调制 |
| weighted − split | 正 | 人数平分，接收者给予反对方较低权重 |

若三轮均值符号不符，当前设置下预测失败。默认 ±1 刺激同时改变多数比例和均值，因此多数与少数组不能分离两者的独立作用。随机种子控制内核噪声，不代表不同的真实受试者。
