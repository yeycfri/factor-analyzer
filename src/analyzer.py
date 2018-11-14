# coding: utf-8

import warnings

import click
import numpy as np
import pandas as pd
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
        click.echo('Factor from %s to %s.' % (self.start_dt, self.end_dt))

        self.start_dt = self.start_dt if self.bdata.start < self.start_dt else self.bdata.start
        self.end_dt = self.end_dt if self.bdata.end > self.end_dt else self.bdata.end

        self.result = dict()

    def analyze(self):
        click.echo('analyze ...')
        st_dt = self.start_dt
        ed_dt = tool.get_trd_day_behind(self.end_dt)
        value = pd.DataFrame(index=tool.get_period_between(st_dt, ed_dt))
        risk = pd.DataFrame(columns=['TotalRtn', 'AnnualRtn', 'Sharpe', 'Alpha', 'Beta',
                                     'Information', 'Sortino', 'MaxDrawDown', 'from', 'to'])

        for i in range(1, self.deciles + 1):
            gname = '全A-%d' % i
            self.result[gname] = self._calc_deciles_rtn(self.hold_interval, i, self.deciles, self.ascending)
            click.echo('Done calc %d deciles.' % i)
            value[gname] = self.result[gname].rtn.cumprod()
            risk.loc[gname] = self._calc_risk_indicator(self.result[gname].rtn)

        value[self.benchmark] = self.bdata.get_bench_rtn_between(self.start_dt, self.end_dt, self.benchmark).cumprod()
        value = value.shift(1)
        value.iloc[0] = 1

        print 'Backtest from %s to %s.' % (self.start_dt, self.end_dt)
        print risk

        risk.plot(kind='bar', grid=True, y=['AnnualRtn', 'Sharpe'], secondary_y=['Sharpe'])
        value.plot(grid=True, figsize=[30, 10])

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

    def _calc_rank_IC(self, interval=1):
        dt_range = tool.get_period_between(self.start_dt, self.end_dt, interval=interval)
        df = pd.DataFrame(np.nan, index=dt_range, columns=['IC', 'pValue'])

        for dt in dt_range:
            factor = self.factor.loc[dt].dropna()
            stks = list(factor.index)
            dt2 = tool.get_relative_day(dt, interval - 1, True)
            rtn = self.bdata.get_stks_rtn_between(dt, dt2, stks).prod()
            df.loc[dt] = stats.spearmanr(rtn, factor, nan_policy='raise')

        return df
