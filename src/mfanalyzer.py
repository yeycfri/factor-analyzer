# -*- coding: utf-8 -*-

import os

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import prettytable
import seaborn as sns
from scipy import stats

import src.tool as tool
from src.data import BasicData


class MFAnalyzer(object):
    # default config
    cfg = {
        'factor_dir': 'factor/',
        'factor_list': None,
        'lazy_load': True,
    }

    def __init__(self, basic_data, **kwargs):
        if not isinstance(basic_data, BasicData):
            raise TypeError('Basic Data Impl Error.')
        self.bdata = basic_data
        self.start_dt = self.bdata.start
        self.end_dt = self.bdata.end

        self.factor_dir = kwargs.get('factor_dir', self.cfg['factor_dir'])
        self.factor_list = kwargs.get('factor_list', self.cfg['factor_list'])
        self.lazy_load = kwargs.get('lazy_load', self.cfg['lazy_load'])

        self.factor = dict()
        if self.factor_list is None:
            self.factor_list = [f[0:-4] for f in os.listdir(self.factor_dir)]
        if not self.lazy_load:
            for f in self.factor_list:
                self.factor[f] = pd.read_csv('%s%s.csv' % (self.factor_dir, f), index_col=0, parse_dates=True)
                self.factor[f].dropna(how='all', inplace=True)
                self.factor[f].sort_index(ascending=True, inplace=True)

        print('Read factor in dir: %s, %s' % (self.factor_dir, sorted(self.factor_list)))

        # 在 matplotlib 中正常显示中文与负号
        plt.rcParams['font.sans-serif'] = ['SimHei']
        plt.rcParams['axes.unicode_minus'] = False

    def two_factor_corr(self, fname1, fname2, interval):
        df = self._calc_factors_corr(fname1, fname2, interval)
        tool.show_corr(interval, df)

    def _calc_factors_corr(self, fname1, fname2, interval=20):
        self.get_factor(fname1)
        self.get_factor(fname2)
        st_dt, ed_dt = tool.smaller_date_period(*[(self.factor[fname1].index[0], self.factor[fname1].index[-1]),
                                                  (self.factor[fname2].index[0], self.factor[fname2].index[-1])])

        dt_range = tool.get_period_between(st_dt, ed_dt, interval=interval)
        df = pd.DataFrame(np.nan, index=dt_range, columns=['%s_%s_corr' % (fname1, fname2), 'pValue'])

        for dt in dt_range:
            f1 = self.factor[fname1].loc[dt].dropna()
            stks1 = f1.index
            f2 = self.factor[fname2].loc[dt, stks1].dropna()
            stks2 = f2.index
            df.loc[dt] = stats.spearmanr(f1[stks2], f2, nan_policy='raise')

        return df

    def two_factor_backtest(self, f1, f2, type_, start=None, end=None, hold=1, benchmark='SZZS', logy=False,
                            filter_paused=True, filter_st=True, domain=None, fig=True, prt=True, stks_func=None):
        self.get_factor(f1['name'])
        self.get_factor(f2['name'])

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

        df = self._calc_deciles_rtn(f1, f2, type_, start, end, hold, filter_paused, filter_st, domain, stks_func)
        ToRtn, AnRtn, Sharpe, Alpha, Beta, Sortino, MaxDrawdown, from_, to_ = tool.calc_risk_indicator(df.rtn, brtn)

        # table of risk indicators
        pt = prettytable.PrettyTable(['TotalRtn', 'AnnualRtn', 'Sharpe', 'Alpha', 'Beta', 'Sortino',
                                      'MaxDrawDown (From ~ To)', 'Turnover', 'Num'])
        pt.add_row(['%.2f%%' % (ToRtn * 100), '%.2f%%' % (AnRtn * 100), '%.3f' % Sharpe, '%.3f' % Alpha, '%.3f' % Beta,
                    '%.3f' % Sortino, '%.2f%% (%s ~ %s)' % (MaxDrawdown * 100, from_.date(), to_.date()),
                    '%.3f' % df.turnover.mean(), '%.3f' % df.num.mean()])
        if prt:
            print('%s-%s-%s Backtest from %s to %s, 基准: %s, 选股: %s' % (
                f1['name'], f2['name'], type_, start.date(), tool.get_trd_day_behind(end).date(), benchmark, domain))
            print(pt)

        if fig:
            tool.plot_net_value(df.rtn, brtn, benchmark, logy)
        return df.rtn, brtn, AnRtn, Sharpe

    def multi_two(self, ftest, fs, type_, start=None, end=None, hold=1, benchmark='SZZS', logy=False,
                  filter_paused=True, filter_st=True, domain=None, stks_func=None):
        f1, f2, r, b, a, s = None, None, None, None, None, None
        for v in fs:
            r1, b1, a1, s1 = self.two_factor_backtest(ftest, v, type_, start, end, hold, benchmark, logy, filter_paused,
                                                      filter_st, domain, fig=False, stks_func=stks_func)
            print("-----------------------------------------------------------------------------------------------")
            if a is None:
                f1, f2, r, b, a, s = ftest, v, r1, b1, a1, s1
                continue
            if a1 > a:
                f1, f2, r, b, a, s = ftest, v, r1, b1, a1, s1
        if type_ == 'sort_on_sort':
            for v in fs:
                r1, b1, a1, s1 = self.two_factor_backtest(v, ftest, type_, start, end, hold, benchmark, logy,
                                                          filter_paused, filter_st, domain, fig=False,
                                                          stks_func=stks_func)
                print("-----------------------------------------------------------------------------------------------")
                if a1 > a:
                    f1, f2, r, b, a, s = v, ftest, r1, b1, a1, s1
        print("Best is %s-%s-%s, AnnualRtn: %.2f%%, Sharpe: %.3f" % (f1['name'], f2['name'], type_, a * 100, s))
        tool.plot_net_value(r, b, benchmark, logy)

    def double_sorts(self, f1, f2, start=None, end=None, hold=1, benchmark='SZZS',
                     filter_paused=True, filter_st=True, domain=None, stks_func=None):
        g1 = ['%s%d' % (f1['name'], i) for i in range(1, f1['deciles'] + 1)]
        g2 = ['%s%d' % (f2['name'], i) for i in range(1, f2['deciles'] + 1)]
        a12 = pd.DataFrame(np.nan, index=g1, columns=g2)
        s12 = pd.DataFrame(np.nan, index=g1, columns=g2)
        a21 = pd.DataFrame(np.nan, index=g2, columns=g1)
        s21 = pd.DataFrame(np.nan, index=g2, columns=g1)
        for i in range(1, f1['deciles'] + 1):
            f1['i_deciles'] = i
            for j in range(1, f2['deciles'] + 1):
                f2['i_deciles'] = j
                _, _, a12.iat[i - 1, j - 1], s12.iat[i - 1, j - 1] = \
                    self.two_factor_backtest(f1, f2, 'sort_on_sort', start, end, hold, benchmark, False,
                                             filter_paused, filter_st, domain, False, False, stks_func)
                _, _, a21.iat[i - 1, j - 1], s21.iat[i - 1, j - 1] = \
                    self.two_factor_backtest(f2, f1, 'sort_on_sort', start, end, hold, benchmark, False,
                                             filter_paused, filter_st, domain, False, False, stks_func)

        # AnRtn 两张热力图
        fig, axes = plt.subplots(nrows=1, ncols=2, figsize=(16, 5))
        sns.heatmap(a12, annot=True, fmt='.3f', ax=axes[0])
        sns.heatmap(a21, annot=True, fmt='.3f', ax=axes[1])
        axes[0].xaxis.set_ticks_position('top')
        axes[1].xaxis.set_ticks_position('top')
        axes[0].yaxis.set_tick_params(rotation=0)
        axes[1].yaxis.set_tick_params(rotation=0)
        axes[0].set_title('AnRtn: first sort %s then %s' % (f1['name'], f2['name']), fontsize=15)
        axes[1].set_title('AnRtn: first sort %s then %s' % (f2['name'], f1['name']), fontsize=15)
        fig.suptitle('AnnualRtn', fontsize=20)
        plt.show()

        # Shp 两张热力图
        fig, axes = plt.subplots(nrows=1, ncols=2, figsize=(16, 5))
        sns.heatmap(s12, annot=True, fmt='.3f', ax=axes[0])
        sns.heatmap(s21, annot=True, fmt='.3f', ax=axes[1])
        axes[0].xaxis.set_ticks_position('top')
        axes[1].xaxis.set_ticks_position('top')
        axes[0].yaxis.set_tick_params(rotation=0)
        axes[1].yaxis.set_tick_params(rotation=0)
        axes[0].set_title('Sharpe: first sort %s then %s' % (f1['name'], f2['name']), fontsize=15)
        axes[1].set_title('Sharpe: first sort %s then %s' % (f2['name'], f1['name']), fontsize=15)
        fig.suptitle('Sharpe', fontsize=20)
        plt.show()

        # 在 f1 第一分组，用 f2 排序分组
        fig, axes = plt.subplots(nrows=1, ncols=2, figsize=(16, 5))
        as12_2on1 = pd.DataFrame(index=a12.columns, columns=['AnnualRtn', 'Sharpe'])
        as12_2on1['AnnualRtn'] = a12.loc['%s1' % f1['name']]
        as12_2on1['Sharpe'] = s12.loc['%s1' % f1['name']]
        as12_2on1.plot(kind='bar', y=['AnnualRtn', 'Sharpe'], ax=axes[0], grid=True, secondary_y=['Sharpe'], rot=0,
                       title='%s1-%d on %s1' % (f2['name'], f2['deciles'], f1['name']))
        as21_2on1 = pd.DataFrame(index=a21.columns, columns=['AnnualRtn', 'Sharpe'])
        as21_2on1['AnnualRtn'] = a21.loc['%s1' % f2['name']]
        as21_2on1['Sharpe'] = a21.loc['%s1' % f2['name']]
        as21_2on1.plot(kind='bar', y=['AnnualRtn', 'Sharpe'], ax=axes[1], grid=True, secondary_y=['Sharpe'], rot=0,
                       title='%s1-%d on %s1' % (f1['name'], f1['deciles'], f2['name']))
        plt.show()

        # 在 f1 排序后的各组，都用 f2 第一分组
        fig, axes = plt.subplots(nrows=1, ncols=2, figsize=(16, 5))
        as12_1on2 = pd.DataFrame(index=a12.index, columns=['AnnualRtn', 'Sharpe'])
        as12_1on2['AnnualRtn'] = a12['%s1' % f2['name']]
        as12_1on2['Sharpe'] = s12['%s1' % f2['name']]
        as12_1on2.plot(kind='bar', y=['AnnualRtn', 'Sharpe'], ax=axes[0], grid=True, secondary_y=['Sharpe'], rot=0,
                       title='%s1-%d with %s1' % (f1['name'], f1['deciles'], f2['name']))
        as21_1on2 = pd.DataFrame(index=a21.index, columns=['AnnualRtn', 'Sharpe'])
        as21_1on2['AnnualRtn'] = a21['%s1' % f1['name']]
        as21_1on2['Sharpe'] = a21['%s1' % f1['name']]
        as21_1on2.plot(kind='bar', y=['AnnualRtn', 'Sharpe'], ax=axes[1], grid=True, secondary_y=['Sharpe'], rot=0,
                       title='%s1-%d with %s1' % (f2['name'], f2['deciles'], f1['name']))
        plt.show()

    def _calc_deciles_rtn(self, f1, f2, type_, start, end, interval=10,
                          filter_paused=True, filter_st=True, domain=None, stks_func=None):
        dt_range = tool.get_period_between(start, end, interval=interval)
        df = pd.DataFrame(np.nan, index=tool.get_period_between(start, end), columns=['rtn', 'turnover', 'num'])

        if stks_func is None:
            stks_func = self.bdata.get_daily_stks

        self.bdata.connect()
        pstn = pd.Series()
        for dt in dt_range:
            old_pstn = pstn

            stks = self.get_two_factor_combination(dt, f1, f2, type_, filter_paused, filter_st, domain, stks_func)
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
        self.bdata.close()

        return df

    def get_two_factor_combination(self, dt, f1, f2, type_, filter_paused, filter_st, domain, stks_func):
        """双因子三种组合方式

        :param dt: trade day
        :param f1: factor, e.g. {'name': 'pe', 'ascending': False, 'i_deciles': 1, 'deciles': 10}
        :param f2: factor, e.g. {'name': 'pe', 'ascending': False, 'i_deciles': 1, 'deciles': 10}
        :param type_: select type: intersection, sort_on_sort, score_addition
        :param filter_paused: bool
        :param filter_st: bool
        :param domain: str
        :param stks_func: daily stks select function func(dt, *args, **kwargs) {return list of codes}

        :return stks: list of stocks
        """

        stks = stks_func(dt, filter_paused=filter_paused, filter_st=filter_st, domain=domain)
        dt_factor1 = self.factor[f1['name']].loc[dt, stks].dropna().sort_values(ascending=f1['ascending'])
        dt_factor2 = self.factor[f2['name']].loc[dt, stks].dropna().sort_values(ascending=f2['ascending'])

        if type_ == 'intersection':
            s1 = len(dt_factor1) // f1['deciles']
            s2 = len(dt_factor2) // f2['deciles']
            return list(set(dt_factor1[s1 * (f1['i_deciles'] - 1):s1 * f1['i_deciles']].index) & set(
                dt_factor2[s2 * (f2['i_deciles'] - 1):s2 * f2['i_deciles']].index))
        if type_ == 'sort_on_sort':
            s1 = len(dt_factor1) // f1['deciles']
            stks = dt_factor1[s1 * (f1['i_deciles'] - 1):s1 * f1['i_deciles']].index
            dt_factor2 = dt_factor2[stks].dropna().sort_values(ascending=f2['ascending'])
            s2 = len(dt_factor2) // f2['deciles']
            return list(dt_factor2[s2 * (f2['i_deciles'] - 1):s2 * f2['i_deciles']].index)
        if type_ == 'score_addition':
            tmp1 = tool.sorted_map_score(dt_factor1, f1['deciles'])
            tmp2 = tool.sorted_map_score(dt_factor2, f2['deciles'])
            combined = (tmp1 + tmp2).dropna().sort_values(ascending=f1['ascending'])
            s = combined.size // f1['deciles']
            return list(combined[:s].index)

    def get_factor(self, name):
        if name not in self.factor_list:
            raise ValueError('No factor named %s.' % name)
        if name not in self.factor:
            self.factor[name] = pd.read_csv('%s%s.csv' % (self.factor_dir, name), index_col=0, parse_dates=True)
            self.factor[name].dropna(how='all', inplace=True)
            self.factor[name].sort_index(ascending=True, inplace=True)
