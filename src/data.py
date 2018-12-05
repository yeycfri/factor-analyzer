# coding: utf-8

import datetime

import click
import numpy as np
import pandas as pd
from sqlalchemy import create_engine

import tool


class LocalBasicData(object):
    def __init__(self, data_dir, db_config):
        click.echo('Loading basic data from %s' % data_dir)
        self.engine = create_engine(
            "mysql+mysqldb://%(user)s:%(passwd)s@%(host)s:%(port)s/%(db)s?charset=%(charset)s" % db_config, echo=False)

        self.close = pd.read_csv(data_dir + 'close-post.csv', index_col=0, parse_dates=True)
        # self.volume = pd.read_csv(data_dir + 'volume-post.csv', index_col=0, parse_dates=True)
        # self.money = pd.read_csv(data_dir + 'money-post.csv', index_col=0, parse_dates=True)
        self.start_end = pd.read_csv(data_dir + 'start_end.csv', index_col=0, parse_dates=[2, 3])
        self.is_st = pd.read_csv(data_dir + 'is_st.csv', index_col=0, parse_dates=True)
        self.paused = pd.read_csv(data_dir + 'paused.csv', index_col=0, parse_dates=True)
        self.mkt_cap = pd.read_csv(data_dir + 'mkt_cap.csv', index_col=0, parse_dates=True)
        self.benchmark = pd.read_csv(data_dir + 'benchmark/close.csv', index_col=0, parse_dates=True)
        self.zjw_info = pd.read_csv(data_dir + 'zjw-info.csv', index_col=0, parse_dates=['start_date'])

        self.rtn = (self.close.shift(-1) / self.close)[:-1]
        self.bench_rtn = (self.benchmark.shift(-1) / self.benchmark)[:-1]

        self.start = self.rtn.index[0]
        self.end = self.rtn.index[-1]

        click.echo('Basic data load finished, from %s to %s.' % (self.start, self.end))

    def get_stk_pool(self, dt, filter_st=False):
        dt = tool.check_trans_date(dt)

        # 剔除上市不足250天的新股
        stks = list(self.start_end[self.start_end.start < dt - datetime.timedelta(250)].index)

        p = self.paused.loc[dt, stks]
        c = self.rtn.loc[dt, stks]
        if filter_st:
            s = self.is_st.loc[dt, stks]
            return list(p[(~np.isnan(c)) & (p == 0) & (~s)].index)
        return list(p[~np.isnan(c) & (p == 0)].index)

    def get_stks_rtn(self, dt, stks):
        return self.rtn.loc[dt, stks]

    def get_stks_mkt_cap(self, dt, stks):
        return self.mkt_cap.loc[dt, stks]

    def get_stks_rtn_between(self, dt1, dt2, stks):
        return self.rtn.loc[dt1:dt2, stks]

    def get_bench_rtn_between(self, dt1, dt2, benchmark):
        return self.bench_rtn.loc[dt1:dt2, benchmark]

    def get_all_stk(self, dt):
        dt = tool.check_trans_date(dt)
        return list(self.start_end[(self.start_end.start <= dt) & (self.start_end.end > dt)].index)

    def get_ind_stk(self, dt, ind_type='zjw'):
        return pd.read_sql(
            "SELECT `ind_code`, `code` FROM yaochengye.jq_stock_industry WHERE `date` = %s AND `ind_type` = %s;",
            self.engine, index_col=['ind_code'], params=(dt, ind_type))
