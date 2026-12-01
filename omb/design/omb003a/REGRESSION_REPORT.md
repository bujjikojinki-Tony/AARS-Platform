# 历史回归执行报告

本轮DESIGN_ONLY下允许核查现有代码与执行历史测试，不开发新功能。将已验证ZIP内source提取到work/omb003a/regression_source，使用冻结Python环境只读运行，PYTHONDONTWRITEBYTECODE=1，pytest缓存关闭，临时DB全部位于work/omb003a/tmp/pytest。

实际结果：**32 passed in 3.10s**，失败0，跳过0。原始JUnit为HISTORICAL_REGRESSION.xml。包含原始OMB-002的26项与FIX新增6项，不是PDIP 37项。

执行命令：
```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=work/omb003a/regression_source/src work/omb002fix/venv/bin/python -m pytest work/omb003a/regression_source/tests -q -p no:cacheprovider --basetemp=work/omb003a/tmp/pytest --junitxml=work/omb003a/HISTORICAL_REGRESSION.xml
```

冻结数据库以mode=ro读取，核查前后SHA256均为63345d8d1adbc327c1c22980a126fc5af7a0afdd182b01e528ae5b9c598f7bf2，未修改。新Task Manager的80项用例全部PLANNED_NOT_EXECUTED，尚无对应实现，不能报80项通过，也不报112项通过。

设计文件的JSON Schema元模式、引用与追溯静态检查另见DESIGN_VALIDATION_RESULTS.json；此类检查不代表任务状态机、签名机制或新数据库已运行。
