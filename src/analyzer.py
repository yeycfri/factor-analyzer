# coding: utf-8

import datetime
import os
import re
import warnings
from StringIO import StringIO

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import prettytable
import seaborn as sns
from scipy import stats

import tool
from data import LocalBasicData

warnings.filterwarnings('ignore')


class Analyzer(object):
    # default config
    cfg = {
        'factor_name': 'default factor',
        'factor_path': 'factor/pe_ratio.csv',
        'hold_interval': 1,
        'deciles': 5,
        'ascending': True,
        'benchmark': '000001.XSHG',
        'start_date': None,
        'end_date': None,
    }

    def __init__(self, basic_data, **kwargs):
        if not isinstance(basic_data, LocalBasicData):
            raise TypeError('Basic Data Impl Error.')
        self.bdata = basic_data
        self.style = self.read_style()

        self.factor_name = kwargs.get('factor_name', self.cfg['factor_name'])
        self.factor_path = kwargs.get('factor_path', self.cfg['factor_path'])
        self.hold_interval = kwargs.get('hold_interval', self.cfg['hold_interval'])
        self.deciles = kwargs.get('deciles', self.cfg['deciles'])
        self.ascending = kwargs.get('ascending', self.cfg['ascending'])
        self.benchmark = kwargs.get('benchmark', self.cfg['benchmark'])
        self.start_dt = kwargs.get('start_date', self.cfg['start_date'])
        self.end_dt = kwargs.get('end_date', self.cfg['end_date'])

        self.factor = pd.read_csv(self.factor_path, index_col=0, parse_dates=True)
        self.factor.sort_index(ascending=True, inplace=True)

        self.start_dt = self.factor.index[0] if self.start_dt is None else self.start_dt
        self.end_dt = self.factor.index[-1] if self.end_dt is None else self.end_dt
        print 'Factor from %s to %s.' % (self.start_dt, self.end_dt)

        self.start_dt = self.start_dt if self.bdata.start < self.start_dt else self.bdata.start
        self.end_dt = self.end_dt if self.bdata.end > self.end_dt else self.bdata.end

        self.result = dict()

    def read_style(self):
        fs = os.listdir('style')
        p = re.compile('style-.*\.csv')
        style = dict()
        for f in fs:
            if p.match(f):
                style_name = f[6:-4]
                style[style_name] = pd.read_csv('style/%s' % f, parse_dates=['begin', 'end'], encoding='utf-8')
                if 'Unnamed: 0' in style[style_name].columns:
                    style[style_name].drop('Unnamed: 0', axis=1, inplace=True)
        return style

    def analyze(self):
        plt.rcParams['font.sans-serif'] = ['SimHei']
        plt.rcParams['axes.unicode_minus'] = False

        print ''
        print '##############################################################################################'
        print '#                                     1. 统计性质                                             #'
        print '##############################################################################################'
        print ''
        print '---------------------------- a. 因子分布和正态转换 ---------------------------------------------'
        print '选取截面为 %s' % self.factor.index[-1].date()
        raw1 = self.factor.iloc[-1]
        if raw1.min() <= 0:
            raw = raw1 - raw1.min() + 1
        else:
            raw = raw1
        t1 = np.log10(raw)
        t2 = np.sqrt(raw)
        t3 = 1. / raw

        fig, axes = plt.subplots(nrows=2, ncols=2, figsize=(16, 10))

        raw.dropna().plot(kind='kde', ax=axes[0][0], title='raw: skew: %.2f, kurt: %.2f' % (raw.skew(), raw.kurt()))
        raw.dropna().plot(kind='hist', density=True, grid=True, ax=axes[0][0])

        t1.dropna().plot(kind='kde', ax=axes[0][1], title='log(x): skew: %.2f, kurt: %.2f' % (t1.skew(), t1.kurt()))
        t1.dropna().plot(kind='hist', density=True, grid=True, ax=axes[0][1])

        t2.dropna().plot(kind='kde', ax=axes[1][0], title='sqrt(x): skew: %.2f, kurt: %.2f' % (t2.skew(), t2.kurt()))
        t2.dropna().plot(kind='hist', density=True, grid=True, ax=axes[1][0])

        t3.dropna().plot(kind='kde', ax=axes[1][1], title='1/x: skew: %.2f, kurt: %.2f' % (t3.skew(), t3.kurt()))
        t3.dropna().plot(kind='hist', density=True, grid=True, ax=axes[1][1])

        plt.show()

        output = StringIO()
        raw.describe().to_csv(output)
        output.seek(0)
        pt = prettytable.from_csv(output, hrules=prettytable.ALL)
        print pt

        print ''
        print '---------------------------- b. 因子覆盖率 ---------------------------------------------'
        c = self._calc_facotr_coverage()
        fig, axes = plt.subplots(nrows=1, ncols=2, figsize=(16, 5))
        c.index.name = None
        c.plot(kind='area', grid=True, ax=axes[0],
               xticks=[datetime.date(y, 1, 1) for y in range(c.index[0].date().year, c.index[-1].date().year + 2)])
        ax = c.plot(kind='hist', grid=True, ax=axes[1])
        tool.bar_annotate(ax, '%d')
        plt.show()

        output = StringIO()
        c.describe().to_csv(output)
        output.seek(0)
        pt = prettytable.from_csv(output, hrules=prettytable.ALL)
        print pt

        print ''
        print '---------------------------- c. 因子自相关性 ---------------------------------------------'
        self.showIC(1, self._calc_self_correlation(1))

        print ''
        print '##############################################################################################'
        print '#                                     2. Alpha                                               #'
        print '##############################################################################################'
        print ''
        print '---------------------------- a. 分位测试 ---------------------------------------------'
        st_dt = self.start_dt
        ed_dt = tool.get_trd_day_behind(self.end_dt)
        value = pd.DataFrame(index=tool.get_period_between(st_dt, ed_dt))

        risk, rslt = self._calc_all_deciles_rtn(self.hold_interval, self.deciles, self.ascending)

        value['Top'] = rslt[1].rtn.cumprod()
        brtn = self.bdata.get_bench_rtn_between(self.start_dt, self.end_dt, self.benchmark)
        value[self.benchmark] = brtn.cumprod()
        value['Top-benchmark'] = ((1 / brtn + rslt[1].rtn) / 2).cumprod()
        value = value.shift(1)
        value.iloc[0] = 1

        print 'Backtest from %s to %s.' % (st_dt, ed_dt)

        risk_to_print = pd.DataFrame(index=risk.index)
        risk_to_print['TotalRtn'] = (risk.TotalRtn * 100).map('{:.2f}%'.format)
        risk_to_print['AnnualRtn'] = (risk.AnnualRtn * 100).map('{:.2f}%'.format)
        risk_to_print['Sharpe'] = risk.Sharpe.map('{:.3f}'.format)
        risk_to_print['Alpha'] = risk.Alpha.map('{:.3f}'.format)
        risk_to_print['Beta'] = risk.Beta.map('{:.3f}'.format)
        risk_to_print['Information'] = risk.Information.map('{:.3f}'.format)
        risk_to_print['Sortino'] = risk.Sortino.map('{:.3f}'.format)
        risk_to_print['MaxDrawDown'] = (risk.MaxDrawDown * 100).map('{:.2f}%'.format)
        risk_to_print['From'] = risk.from_
        risk_to_print['To'] = risk.to
        output = StringIO()
        risk_to_print.to_csv(output)
        output.seek(0)
        pt = prettytable.from_csv(output, hrules=prettytable.ALL)
        print pt

        fig, axes = plt.subplots(ncols=2, nrows=1, figsize=(16, 5))
        risk.plot(kind='bar', y=['TotalRtn'], ax=axes[0], grid=True, rot=0)
        risk.plot(kind='bar', y=['AnnualRtn', 'Sharpe'], ax=axes[1], grid=True, secondary_y=['Sharpe'], rot=0)
        plt.show()

        fig, axes = plt.subplots()
        value.plot(grid=True, figsize=[30, 10], ax=axes)
        axes.set_ylabel('net value', fontsize=15)
        plt.show()

        print ''
        print '---------------------------- b. IC测试 ---------------------------------------------'
        for i in [1, 20, 60]:
            self.showIC(i, self._calc_rank_IC(hold=i))

        print ''
        print '##############################################################################################'
        print '#                                        3. Turnover                                         #'
        print '##############################################################################################'
        pt = prettytable.PrettyTable(header=False, hrules=prettytable.ALL)
        fig, axes = plt.subplots(ncols=3, nrows=1, figsize=(16, 5))
        for i, v in enumerate([1, 20, 60]):
            t = self._calc_deciles_rtn(v, 1, self.deciles, self.ascending)
            t['date'] = t.index
            t.plot(kind='scatter', grid=True, ax=axes[i], x=['date'], y=['turnover'])

            pt.add_column(0, ['Interval', 'Turnover Mean', 'Turnover No 0 Mean'], align='l')
            pt.add_column(1, [v, t.turnover.mean(), t[t.turnover != 0].turnover.mean()], align='r')
        plt.show()
        print pt

        print ''
        print '##############################################################################################'
        print '#                                     4. 因子衰减分析                                         #'
        print '##############################################################################################'
        print ''
        print '---------------------------- a. 时间衰减 ---------------------------------------------'
        delay = range(10)
        hold = [1, 5, 10, 20, 30, 40, 50, 60]
        time_ic = self._time_weaken(delay, hold)

        print '0-delay, test hold'
        delay0 = pd.DataFrame(np.nan, index=hold, columns=['IC Mean', 'IC Std', 'IC > 0'])
        for i in hold:
            tmp = time_ic[0][i]['IC']
            delay0.at[i, 'IC Mean'] = tmp.mean()
            delay0.at[i, 'IC Std'] = tmp.std()
            delay0.at[i, 'IC > 0'] = tmp[tmp > 0].count() / np.float64(len(tmp))
        self.show_groups_IC('hold', delay0)

        print '10-hold, test delay'
        hold10 = pd.DataFrame(np.nan, index=delay, columns=['IC Mean', 'IC Std', 'IC > 0'])
        for i in delay:
            tmp = time_ic[i][10]['IC']
            hold10.at[i, 'IC Mean'] = tmp.mean()
            hold10.at[i, 'IC Std'] = tmp.std()
            hold10.at[i, 'IC > 0'] = tmp[tmp > 0].count() / np.float64(len(tmp))
        self.show_groups_IC('delay', hold10)

        # delay-hold heatmap
        ic_mean = pd.DataFrame(np.nan, index=delay, columns=hold)
        for i in delay:
            for j in hold:
                ic_mean.at[i, j] = time_ic[i][j]['IC'].mean()
        fig, axes = plt.subplots(figsize=(17, 7))
        sns.heatmap(ic_mean, annot=True, fmt='.4f', ax=axes)
        axes.set_ylabel('delay', fontsize=18)
        axes.set_xlabel('hold', fontsize=18)
        axes.set_title('delay-hold IC mean heatmap', fontsize=18)
        plt.show()

        print ''
        print '---------------------------- b. 规模衰减 ---------------------------------------------'
        print u'按市值从小到大分组，计算1日IC'
        mkt_cap_ic = self._scale_weaken()
        pic = pd.DataFrame(index=mkt_cap_ic.columns)
        pic['IC Mean'] = mkt_cap_ic.mean()
        pic['IC Std'] = mkt_cap_ic.std()
        pic['IC > 0'] = mkt_cap_ic[mkt_cap_ic > 0].count() / np.float64(len(mkt_cap_ic))
        self.show_groups_IC('mkt_cap', pic)

        print ''
        print '---------------------------- c. 行业分析 ---------------------------------------------'
        ind_ic = self._calc_industry_rank_IC()
        tmp = pd.DataFrame(np.nan, index=ind_ic.columns, columns=['IC Mean', 'IC Std', 'IC > 0'])
        tmp['IC Mean'] = ind_ic.mean(skipna=True)
        tmp['IC Std'] = ind_ic.std(skipna=True)
        tmp['IC > 0'] = ind_ic[ind_ic > 0].count() / ind_ic.count()
        tmp['ind_code'] = tmp.index
        tmp['ind_name'] = self.bdata.zjw_info['name']
        tmp['ind'] = tmp.apply(lambda x: '%s-%s' % (x.ind_code, x.ind_name), axis=1)
        tmp.set_index('ind', inplace=True)
        self.show_groups_IC('zjw industry ascending', tmp.sort_values('IC Mean', ascending=True)[:10],
                            horizontal=True, figsize=(20, 8))
        self.show_groups_IC('zjw industry descending', tmp.sort_values('IC Mean', ascending=False)[:10],
                            horizontal=True, figsize=(20, 8))

        print ''
        print '##############################################################################################'
        print '#                                     5. 因子情境分析                                         #'
        print '##############################################################################################'
        ic = time_ic[0][1]
        for style in self.style:
            colorset = ['blue', 'green', 'black', 'purple', 'orange', 'red']
            s = self.style[style]
            sic = dict()
            sidx = dict()
            for sname in set(s['style']):
                sic[sname] = pd.Series()
                sidx[sname] = []

            df = pd.DataFrame({'IC Mean': np.nan, 'IC > 0': np.nan, 'IC Std': np.nan, 'style': ''},
                              index=s.apply(lambda x: '%s~%s-%s' % (x.begin.date(), x.end.date(), x.style), axis=1))

            for i in s.index:
                tmpic = ic[s.at[i, 'begin']:s.at[i, 'end']]['IC']

                sname = s.at[i, 'style']
                sic[sname] = sic[sname].append(tmpic)
                sidx[sname].append(i)

                index = '%s~%s-%s' % (s.at[i, 'begin'].date(), s.at[i, 'end'].date(), s.at[i, 'style'])
                df.at[index, 'IC Mean'] = tmpic.mean()
                df.at[index, 'IC > 0'] = tmpic[tmpic > 0].count() / np.float64(tmpic.size)
                df.at[index, 'IC Std'] = tmpic.std()
                df.at[index, 'style'] = s.at[i, 'style']

            fig, axes = plt.subplots(nrows=1, ncols=2, figsize=(14, 6), sharey=True)
            ax1 = df.plot(kind='barh', y=['IC Mean'], grid=True, ax=axes[0], legend=False, title='IC Mean', fontsize=12)
            ax2 = df.plot(kind='barh', y=['IC > 0'], grid=True, ax=axes[1], legend=False, title='IC > 0')
            for k, v in sidx.iteritems():
                c = colorset.pop(0)
                for i in v:
                    ax1.patches[i].set_color(c)
                    ax2.patches[i].set_color(c)
            tool.barh_annotate(ax1, '%.3f')
            tool.barh_annotate(ax2, '%.3f')
            fig.suptitle('<%s> Style IC' % style, fontsize=20)
            plt.show()

            pt = prettytable.PrettyTable(['Style', 'IC Mean', 'IC Std', 'IC > 0'])
            for s in sic:
                ix = sic[s]
                pt.add_row([s, ix.mean(), ix.std(), ix[ix > 0].count() / np.float64(ix.size)])
            pt.float_format = '.4'
            print pt

    @staticmethod
    def showIC(interval, df, figsize=(16, 5)):
        ic = df.IC
        pv = df.pValue
        df['IC-MA20'] = df.IC.rolling(20).mean()

        fig, ax = plt.subplots()
        df.plot(kind='line', y=['IC', 'IC-MA20'], ax=ax, grid=True, figsize=figsize)
        plt.show()

        pt = prettytable.PrettyTable(['Field1', 'Value1', 'Field2', 'Value2'], hrules=prettytable.ALL)
        pt.add_row(['IC Mean', ic.mean(), 'P-Value Mean', pv.mean()])
        pt.add_row(['IC Abs Mean', ic.abs().mean(), 'P-Value < 0.05', 1. * pv[pv < 0.05].count() / pv.count()])
        pt.add_row(['IC Std', ic.std(), 'P-Value > 0.05', 1. * pv[pv > 0.05].count() / pv.count()])
        pt.add_row(['IC > 0', 1. * ic[ic > 0].count() / ic.count(), '', ''])
        pt.add_row(['IC < 0', 1. * ic[ic < 0].count() / ic.count(), '', ''])
        pt.align['Field1'] = 'l'
        pt.align['Value1'] = 'r'
        pt.align['Field2'] = 'l'
        pt.align['Value2'] = 'r'
        pt.float_format = '.3'

        print 'IC interval %d from %s to %s, %d periods.' % (interval, df.index[0].date(), df.index[-1].date(), len(df))
        print pt

    @staticmethod
    def show_groups_IC(group_name, df, figsize=(16, 5), rot=0, horizontal=False, fontsize=15):
        if horizontal:
            fig, axes = plt.subplots(ncols=3, nrows=1, figsize=figsize, sharey=True)
            ax1 = df.plot(kind='barh', grid=True, ax=axes[0], y=['IC Mean'], rot=rot, title='IC Mean', legend=False,
                          fontsize=fontsize)
            ax2 = df.plot(kind='barh', grid=True, ax=axes[1], y=['IC Std'], rot=rot, title='IC Std', legend=False,
                          fontsize=fontsize)
            ax3 = df.plot(kind='barh', grid=True, ax=axes[2], y=['IC > 0'], rot=rot, title='IC > 0', legend=False,
                          fontsize=fontsize)
            tool.barh_annotate(ax1, '%.3f')
            tool.barh_annotate(ax2, '%.3f')
            tool.barh_annotate(ax3, '%.3f')
        else:
            fig, axes = plt.subplots(ncols=3, nrows=1, figsize=figsize)
            ax1 = df.plot(kind='bar', grid=True, ax=axes[0], y=['IC Mean'], rot=rot, title='IC Mean', legend=False)
            ax2 = df.plot(kind='bar', grid=True, ax=axes[1], y=['IC Std'], rot=rot, title='IC Std', legend=False)
            ax3 = df.plot(kind='bar', grid=True, ax=axes[2], y=['IC > 0'], rot=rot, title='IC > 0', legend=False)
            tool.bar_annotate(ax1, '%.3f')
            tool.bar_annotate(ax2, '%.3f')
            tool.bar_annotate(ax3, '%.3f')

        fig.suptitle('<%s> IC Properties' % group_name, fontsize=20)
        ax1.set_xlabel(group_name, fontsize=15)
        ax2.set_xlabel(group_name, fontsize=15)
        ax3.set_xlabel(group_name, fontsize=15)

        plt.show()

    def _deciles_stks(self, dt, i_deciles, deciles, ascending):
        stks = self.bdata.get_stk_pool(dt, True)
        dt_factor = self.factor.loc[dt, stks].dropna().sort_values(ascending=ascending)
        s = len(dt_factor) / deciles
        return list(dt_factor[s * (i_deciles - 1):s * i_deciles].index)

    def _calc_deciles_rtn(self, interval=20, i_deciles=1, deciles=10, ascending=True):
        dt_range = tool.get_period_between(self.start_dt, self.end_dt, interval=interval)
        df = pd.DataFrame(np.nan, index=tool.get_period_between(self.start_dt, self.end_dt),
                          columns=['rtn', 'turnover', 'num'])

        pstn = pd.Series()
        for dt in dt_range:
            old_pstn = pstn

            stks = self._deciles_stks(dt, i_deciles, deciles, ascending)
            dt2 = tool.get_relative_day(dt, interval - 1, cut_to_today=True)
            rtn = self.bdata.get_stks_rtn_between(dt, dt2, stks)
            pstn = rtn.prod()

            cumrtn = rtn.cumprod().mean(axis=1)
            daily_rtn = cumrtn / cumrtn.shift(1)
            daily_rtn[0] = cumrtn[0]

            df.loc[dt:dt2, 'rtn'] = daily_rtn
            df.loc[dt:dt2, 'num'] = len(stks)
            df.loc[dt:dt2, 'turnover'] = 0

            df.loc[dt, 'turnover'] = self._calc_turnover(old_pstn, pstn)

        return df

    def _calc_all_deciles_rtn(self, interval=20, deciles=10, ascending=True):
        dt_range = tool.get_period_between(self.start_dt, self.end_dt, interval=interval)
        rslt = dict()
        for i in range(1, deciles + 1):
            rslt[i] = pd.DataFrame(np.nan, index=tool.get_period_between(self.start_dt, self.end_dt),
                                   columns=['rtn', 'num'])

        for dt in dt_range:
            dt2 = tool.get_relative_day(dt, interval - 1, cut_to_today=True)
            all_stks = self.bdata.get_stk_pool(dt, True)
            dt_factor = self.factor.loc[dt, all_stks].dropna().sort_values(ascending=ascending)
            s = len(dt_factor) / deciles
            for i in range(1, deciles + 1):
                stks = list(dt_factor[s * (i - 1):s * i].index)
                rtn = self.bdata.get_stks_rtn_between(dt, dt2, stks)
                cumrtn = rtn.cumprod().mean(axis=1)
                daily_rtn = cumrtn / cumrtn.shift(1)
                daily_rtn[0] = cumrtn[0]

                rslt[i].loc[dt:dt2, 'rtn'] = daily_rtn
                rslt[i].loc[dt:dt2, 'num'] = len(stks)

        risk = pd.DataFrame(columns=['TotalRtn', 'AnnualRtn', 'Sharpe', 'Alpha', 'Beta',
                                     'Information', 'Sortino', 'MaxDrawDown', 'from_', 'to'])
        for i in range(1, deciles + 1):
            risk.loc[i] = self._calc_risk_indicator(rslt[i].rtn)
        return risk, rslt

    def _calc_risk_indicator(self, rtn):
        brtn = self.bdata.get_bench_rtn_between(rtn.index[0], rtn.index[-1], self.benchmark)

        ToRtn = rtn.prod() - 1
        AnRtn = (ToRtn + 1) ** (250. / rtn.size) - 1
        AlgoVol = rtn.std() * (250 ** 0.5)
        Sharpe = AnRtn / AlgoVol
        Beta = rtn.cov(brtn) / brtn.var()
        ToRtn_b = brtn.prod() - 1
        AnRtn_b = (ToRtn_b + 1) ** (250. / brtn.size) - 1
        FreeRtn = 0.04
        Alpha = AnRtn - (FreeRtn + Beta * (AnRtn_b - FreeRtn))
        InfoRatio = (AnRtn - AnRtn_b) / ((rtn - brtn).std() * (250 ** 0.5))
        DownRisk = self._calc_downside_risk(rtn)
        Sortino = (AnRtn - FreeRtn) / DownRisk
        MaxDrawdown, from_, to_ = self._calc_max_drawdown(rtn)

        return ToRtn, AnRtn, Sharpe, Alpha, Beta, InfoRatio, Sortino, MaxDrawdown, from_, to_

    @staticmethod
    def _calc_downside_risk(rtn):
        sum = 0
        for i, v in enumerate(rtn):
            r = rtn[:i + 1].mean()
            sum += (v - r) ** 2 if v < r else 0
        return (sum * 250 / rtn.size) ** 0.5

    @staticmethod
    def _calc_max_drawdown(rtn):
        crtn = rtn.cumprod()
        min_ = 1
        d1 = d2 = 0

        for i, v1 in enumerate(crtn):
            for j, v2 in enumerate(crtn[i + 1:]):
                tmp = v2 / v1
                if tmp < min_:
                    min_ = tmp
                    d1, d2 = i, j + 1

        return 1 - min_, crtn.index[d1], crtn.index[d1 + d2]

    @staticmethod
    def _calc_turnover(pstn1, pstn2):
        if pstn1.empty:
            if pstn2.empty:
                return 0
            else:
                return 1
        else:
            if pstn2.empty:
                return 1

        pstn1 = pstn1 / pstn1.size
        totval = pstn1.sum()
        trdval = 0
        f2 = totval / pstn2.size

        for stk in pstn1.index:
            # 调出标的
            if stk not in pstn2.index:
                trdval += pstn1[stk]
            # 保留标的
            else:
                trdval += abs(pstn1[stk] - f2)

        for stk in pstn2.index:
            # 调入标的
            if stk not in pstn1.index:
                trdval += f2

        return trdval / totval

    def _calc_facotr_coverage(self):
        c = pd.Series(index=self.factor.index)
        for i in c.index:
            c[i] = float(self.factor.loc[i].count()) / len(self.bdata.get_all_stk(i))
        return c

    def _calc_rank_IC(self, hold=1, delay=0):
        dt_range = tool.get_period_between(self.start_dt, self.end_dt, interval=hold + delay)
        df = pd.DataFrame(np.nan, index=dt_range, columns=['IC', 'pValue'])

        for dt in dt_range:
            stks = self.bdata.get_stk_pool(dt)
            factor = self.factor.loc[dt, stks].dropna()
            stks = list(factor.index)
            dt1 = tool.get_relative_day(dt, delay, True)
            dt2 = tool.get_relative_day(dt1, hold - 1, True)
            rtn = self.bdata.get_stks_rtn_between(dt1, dt2, stks).prod()
            df.loc[dt] = stats.spearmanr(rtn, factor, nan_policy='raise')

        return df

    def _scale_weaken(self, deciles=5):
        """"Ascending sort by market cap, divide to groups"""

        dt_range = tool.get_period_between(self.start_dt, self.end_dt, interval=1)
        df = pd.DataFrame(np.nan, index=dt_range, columns=range(1, deciles + 1))

        for dt in dt_range:
            stks = self.bdata.get_stk_pool(dt)
            factor = self.factor.loc[dt, stks].dropna()
            stks = list(factor.index)
            mkt_cap = self.bdata.get_stks_mkt_cap(dt, stks).dropna().sort_values(ascending=True)
            s = mkt_cap.size / deciles
            for i in range(1, deciles + 1):
                stocks = list(mkt_cap[s * (i - 1):s * i].index)
                rtn = self.bdata.get_stks_rtn(dt, stocks)
                df.at[dt, i], _ = stats.spearmanr(rtn, factor[stocks], nan_policy='raise')

        return df

    def _time_weaken(self, delay, hold):
        ic = dict()
        for i in delay:
            ic[i] = dict()
            for j in hold:
                ic[i][j] = self._calc_rank_IC(hold=j, delay=i)

        return ic

    def _calc_industry_rank_IC(self):
        dt_range = tool.get_period_between(self.start_dt, self.end_dt)
        df = pd.DataFrame(np.nan, index=dt_range, columns=self.bdata.zjw_info.index)

        for dt in dt_range:
            stks = self.bdata.get_stk_pool(dt)
            factor = self.factor.loc[dt, stks].dropna()
            stks = set(factor.index)
            rtn = self.bdata.get_stks_rtn(dt, stks)

            ind_stk = self.bdata.get_ind_stk(dt)
            for ind in set(ind_stk.index):
                istks = stks & set(ind_stk.loc[ind].code)
                if len(istks) < 10:
                    continue
                df.at[dt, ind], _ = stats.spearmanr(rtn[istks], factor[istks], nan_policy='raise')

        return df

    def _calc_self_correlation(self, interval=1):
        dt_range = tool.get_period_between(self.start_dt, self.end_dt, interval=interval)
        df = pd.DataFrame(np.nan, index=dt_range[:-1], columns=['IC', 'pValue'])

        for i, dt in enumerate(dt_range[:-1]):
            f1 = self.factor.loc[dt].dropna()
            stks1 = f1.index
            f2 = self.factor.loc[dt_range[i + 1], stks1].dropna()
            stks2 = f2.index
            df.loc[dt] = stats.spearmanr(f1[stks2], f2, nan_policy='raise')

        return df
