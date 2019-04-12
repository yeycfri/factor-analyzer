# Factor Analyzer

# Update
- 2019-04-12 15:45
    - 基础数据更新至2019-03-22
    - 迁移到python 3.7
    - self-defined daily stks select function
    - multi two factor backtest
    - double sorts
- 2019-02-26 17:25
    - 基础数据更新至2019-02-20
    - 新增multi-factor.ipynb
    - 双因子相关性
    - 双因子回测，三种结合方式
- 2019-01-08 19:45
    - 基础数据更新：trade_dates.json, benchmark/close.csv
    - 新增report-new.ipynb，将各个部分拆分方便分别调用及调参
    - 1.a. 因子分布支持选择不同的交易日截面，新增三张图：均值、偏度、峰度
    - 1.b. 因子覆盖率支持指定三种指数样本股范围及组合（SZ50 / HS300 / ZZ500）
    - 2.a. 分位回测支持指定时间区间回测，支持指定基准指数，超额收益曲线改为除法版
- 2018-12-24 15:17 基础数据 style/ 增加更多情境划分
- 2018-12-14 16:19 报告内容重新组织，style/ 数据更新

# Install

```bash
git clone http://172.16.5.77/yaochengye/factor-analyzer.git
```

## basic-data / factor / style

在 \\\myfile\Quants\factor-analyzer，将上面三个文件夹复制到本地git目录下

# Environment

Python `3.7`

建议直接安装`anaconda py3`版本，方便组内代码环境统一

再运行以下命令（也可直接运行）

```bash
pip install -r requirements.txt
```

conda 添加仓库镜像，加速安装包

```bash
conda config --add channels https://mirrors.tuna.tsinghua.edu.cn/anaconda/pkgs/free/
conda config --add channels https://mirrors.tuna.tsinghua.edu.cn/anaconda/pkgs/main/
conda config --set show_channel_urls yes
```

# Usage

- jupyter notebook 
- open single-factor.ipynb or multi-factor.ipynb
- edit cfg
- run all cells

# Factor CSV Format

- columns = 股票列表
- index = 交易日序列
- 含义为：某只股票在某个交易日 *开盘前* 对应的因子值，注意避免未来函数

# Style CSV Format

风格文件放置在style目录下，命名格式为style-mkt_cap.csv，mkt_cap将作为风格名

csv格式如下，*utf-8* 编码

```bash
begin,end,style
2005-05-27,2006-05-08,大市值
2006-05-09,2006-10-16,小市值
2006-10-17,2007-01-04,大市值
2007-01-05,2007-05-23,小市值
2007-05-24,2007-10-29,大市值
2007-10-30,2008-03-12,小市值
2008-03-13,2008-10-13,大市值
2008-10-14,2010-09-15,小市值
2010-09-16,2013-02-05,大市值
2013-02-06,2014-10-14,小市值
2014-10-15,2015-01-05,大市值
2015-01-06,2016-11-22,小市值
2016-11-23,2018-11-06,大市值
```
