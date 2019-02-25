# coding: utf-8

import datetime
import os

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import prettytable

import tool
from data import LocalBasicData


class MFAnalyzer(object):
    # default config
    cfg = {
        'factor_dir': 'factor/',
    }

    def __init__(self, basic_data, **kwargs):
        if not isinstance(basic_data, LocalBasicData):
            raise TypeError('Basic Data Impl Error.')
        self.bdata = basic_data
        self.start_dt = self.bdata.start
        self.end_dt = self.bdata.end

        self.factor_dir = kwargs.get('factor_dir', self.cfg['factor_dir'])

        self.factor = dict()
        for f in os.listdir(self.factor_dir):
            self.factor[f[0:-4]] = pd.read_csv(self.factor_dir + f, index_col=0, parse_dates=True)
            self.factor[f[0:-4]].dropna(how='all', inplace=True)
            self.factor[f[0:-4]].sort_index(ascending=True, inplace=True)

        print 'Read factor in dir: %s, %s' % (self.factor_dir, sorted(self.factor.keys()))

        # 在matplotlib中正常显示中文与负号
        plt.rcParams['font.sans-serif'] = ['SimHei']
        plt.rcParams['axes.unicode_minus'] = False

    def _calc_factors_corr(self, f1, f2, interval=1):
        st_dt = min(self.factor[f1].index[0], self.factor[f2].index[0])
        ed_dt = min(self.factor[f1].index[-1], self.factor[f2].index[-1])

        dt_range = tool.get_period_between(st_dt, ed_dt, interval=interval)

        print dt_range

    def two_factor_backtest(self, f1, f2, type_, start=None, end=None, hold=1, benchmark='SZZS', logy=False,
                            domain=None):
        if (f1['name'] not in self.factor.keys()) or (f2['name'] not in self.factor.keys()):
            raise ValueError('No factor named %s or %s' % (f1['name'], f2['name']))

        brtn = self.bdata.get_bench_rtn_between(self.start_dt, self.end_dt, benchmark).dropna()
        date_periods = [(self.start_dt, self.end_dt), (brtn.index[0], brtn.index[-1])]
        if (start is not None) and (end is not None):
            start = tool.check_trans_date(start)
            end = tool.check_trans_date(end)
            start = tool.get_trd_day_or_behind(start)
            end = tool.get_trd_day_or_before(end)
            date_periods += [(start, end)]
        if domain is not None:
            indices = domain.split('+')
            for i in indices:
                tmp = self.bdata.get_bench_rtn_between(self.start_dt, self.end_dt, i).dropna()
                date_periods += [(tmp.index[0], tmp.index[-1])]

        date_periods += [(self.factor[f1['name']].index[0], self.factor[f1['name']].index[-1]),
                         (self.factor[f2['name']].index[0], self.factor[f2['name']].index[-1])]

        start, end = tool.smaller_date_period(*date_periods)
        brtn = brtn[start:end]

        st_dt = start
        ed_dt = tool.get_trd_day_behind(end)
        value = pd.DataFrame(index=tool.get_period_between(st_dt, ed_dt))
        print 'Backtest from %s to %s.' % (st_dt, ed_dt)
        print u'基准: %s, 选股范围: %s' % (benchmark, domain)

        df = self._calc_deciles_rtn(f1, f2, type_, start, end, hold)
        ToRtn, AnRtn, Sharpe, Alpha, Beta, Sortino, MaxDrawdown, from_, to_ = tool.calc_risk_indicator(df.rtn, brtn)

        pt = prettytable.PrettyTable(['TotalRtn', 'AnnualRtn', 'Sharpe', 'Alpha', 'Beta', 'Sortino',
                                      'MaxDrawDown (From ~ To)', 'Turnover', 'Num'])
        pt.add_row(['%.2f%%' % (ToRtn * 100), '%.2f%%' % (AnRtn * 100), '%.3f' % Sharpe, '%.3f' % Alpha, '%.3f' % Beta,
                    '%.3f' % Sortino, '%.2f%% (%s ~ %s)' % (MaxDrawdown * 100, from_.date(), to_.date()),
                    '%.3f' % df.turnover.mean(), '%.3f' % df.num.mean()])
        print pt

        # 单位净值曲线: 第一分位, 基准, 超额
        value['Top'] = df.rtn.cumprod()
        value[benchmark] = brtn.cumprod()
        value['Exceed Rtn'] = value['Top'] / value[benchmark]
        value = value.shift(1)
        value.iloc[0] = 1

        # 单位净值曲线图
        fig, axes = plt.subplots()
        value.plot(grid=True, figsize=[30, 10], ax=axes, logy=logy,
                   xticks=[datetime.date(y, 1, 1) for y in
                           range(value.index[0].date().year, value.index[-1].date().year + 2)])
        axes.set_ylabel('Net Value', fontsize=15)
        plt.show()

    def _calc_deciles_rtn(self, f1, f2, type_, start, end, interval=10):
        dt_range = tool.get_period_between(start, end, interval=interval)
        df = pd.DataFrame(np.nan, index=tool.get_period_between(start, end), columns=['rtn', 'turnover', 'num'])

        pstn = pd.Series()
        for dt in dt_range:
            old_pstn = pstn

            stks = self.stks_func(dt, f1, f2, type_)
            dt2 = tool.get_relative_day(dt, interval - 1, cut_to_today=True)
            rtn = self.bdata.get_stks_rtn_between(dt, dt2, stks)
            pstn = rtn.prod()

            cumrtn = rtn.cumprod().mean(axis=1)
            daily_rtn = cumrtn / cumrtn.shift(1)
            daily_rtn[0] = cumrtn[0]

            df.loc[dt:dt2, 'rtn'] = daily_rtn
            df.loc[dt:dt2, 'num'] = len(stks)
            df.loc[dt:dt2, 'turnover'] = 0

            df.loc[dt, 'turnover'] = tool.calc_turnover(old_pstn, pstn)

        return df

    def stks_func(self, dt, f1, f2, type_):
        """双因子分别排序，两个分位取交集

        :param dt: trade day
        :param f1: factor, e.g. {'name': 'pe', 'ascending': False, 'i_deciles': 1, 'deciles': 10}
        :param f2: factor, e.g. {'name': 'pe', 'ascending': False, 'i_deciles': 1, 'deciles': 10}
        :param type_: select type: subset, double_sort, score

        :return stks: list of stocks
        """

        stks = self.bdata.get_stk_pool(dt, filter_st=True)
        dt_factor1 = self.factor[f1['name']].loc[dt, stks].dropna().sort_values(ascending=f1['ascending'])
        dt_factor2 = self.factor[f2['name']].loc[dt, stks].dropna().sort_values(ascending=f2['ascending'])

        if type_ == 'subset':
            s1 = len(dt_factor1) / f1['deciles']
            s2 = len(dt_factor2) / f2['deciles']
            return list(set(dt_factor1[s1 * (f1['i_deciles'] - 1):s1 * f1['i_deciles']].index) & set(
                dt_factor2[s2 * (f2['i_deciles'] - 1):s2 * f2['i_deciles']].index))
        if type_ == 'double_sort':
            s1 = len(dt_factor1) / f1['deciles']
            stks = dt_factor1[s1 * (f1['i_deciles'] - 1):s1 * f1['i_deciles']].index
            dt_factor2 = dt_factor2[stks].dropna().sort_values(ascending=f2['ascending'])
            s2 = len(dt_factor2) / f2['deciles']
            return list(dt_factor2[s2 * (f2['i_deciles'] - 1):s2 * f2['i_deciles']].index)
        if type_ == 'score':
            tmp1 = tool.sorted_group_map_score(dt_factor1, f1['deciles'])
            tmp2 = tool.sorted_group_map_score(dt_factor2, f2['deciles'])
            combined = (tmp1 + tmp2).dropna().sort_values(ascending=f1['ascending'])
            s = combined.size / f1['deciles']
            return list(combined[:s].index)
