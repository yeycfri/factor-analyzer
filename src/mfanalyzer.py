# coding: utf-8

import os

import matplotlib.pyplot as plt
import pandas as pd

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

        self.factor_dir = kwargs.get('factor_dir', self.cfg['factor_dir'])

        self.factor = dict()
        for f in os.listdir(self.factor_dir):
            self.factor[f[0:-4]] = pd.read_csv(self.factor_dir + f, index_col=0, parse_dates=True)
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

    def sort_subset(self):
        """双因子分别排序，第一分位取交集"""
        pass

    def sort_on_sort(self):
        """A因子排序取第一分位，再用B因子排序取第一分位"""
        pass

    def score_sort(self):
        """双因子分别排序打分，分数相加排序取第一分位"""
        pass
