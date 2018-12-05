# Factor Analyzer

# Install

```bash
git pull http://172.16.5.77/yaochengye/factor-analyzer.git
```

## Basic data

基础数据在 \\myfile\Quants\factor-analyzer，复制到本地git目录下

# Usage

- jupyter notebook run report.ipynb
- edit cfg
- run all cells

# Factor CSV Format

- columns = 股票列表
- index = 交易日序列
- 含义为：某只股票在某个交易日对应的因子值

# Style CSV Format

风格文件放置在style目录下，命名格式为style-mkt_cap.csv，mkt_cap将作为风格名

csv格式如下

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
