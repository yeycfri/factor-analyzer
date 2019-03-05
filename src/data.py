# coding: utf-8

import datetime

import click
import mysql.connector
import numpy as np
import pandas as pd
from sqlalchemy import create_engine

import tool


class LocalBasicData(object):
    def __init__(self, data_dir, db_config):
        self.bench_code = {
            'SZZS': '000001.XSHG',
            'SZCZ': '399001.XSHE',
            'ZXBZ': '399005.XSHE',
            'CYBZ': '399006.XSHE',
            'SZ50': '000016.XSHG',
            'HS300': '000300.XSHG',
            'ZZ500': '000905.XSHG'
        }
        click.echo('Loading basic data from %s' % data_dir)
        self.engine = create_engine(
            "mysql+mysqlconnector://%(user)s:%(passwd)s@%(host)s:%(port)s/%(db)s?charset=%(charset)s" % db_config,
            echo=False)
        self.db_cfg = db_config
        self.conn = None
        self.cursor = None

        self.close_price = pd.read_csv(data_dir + 'close-post.csv', index_col=0, parse_dates=True)
        self.start_end = pd.read_csv(data_dir + 'start_end.csv', index_col=0, parse_dates=[2, 3])
        self.is_st = pd.read_csv(data_dir + 'is_st.csv', index_col=0, parse_dates=True)
        self.paused = pd.read_csv(data_dir + 'paused.csv', index_col=0, parse_dates=True)
        self.mkt_cap = pd.read_csv(data_dir + 'mkt_cap.csv', index_col=0, parse_dates=True)
        self.benchmark = pd.read_csv(data_dir + 'benchmark/close.csv', index_col=0, parse_dates=True)
        self.zjw_info = pd.read_csv(data_dir + 'zjw-info.csv', index_col=0, parse_dates=['start_date'])

        self.rtn = (self.close_price.shift(-1) / self.close_price)[:-1]
        self.bench_rtn = (self.benchmark.shift(-1) / self.benchmark)[:-1]

        self.start = self.rtn.index[0]
        self.end = self.rtn.index[-1]

        click.echo('Basic data load finished, from %s to %s.' % (self.start.date(), self.end.date()))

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

    def get_bench_rtn_between(self, dt1, dt2, bench_name):
        return self.bench_rtn.loc[dt1:dt2, self.bench_code[bench_name]]

    def get_all_stk(self, dt):
        dt = tool.check_trans_date(dt)
        return list(self.start_end[(self.start_end.start <= dt) & (self.start_end.end > dt)].index)

    def get_index_stk(self, dt, domain):
        """
        从数据库获取指数样本股

        :param dt: 交易日
        :param domain: HS300, ZZ500, SZ50, 或者前三者以'+'组合, 例: 'HS300+ZZ500'
        :return: a list of stock codes
        """
        if '+' not in domain:
            self.cursor.execute("SELECT `code` FROM yaochengye.jq_stock_index WHERE `date` = %s AND `index_name` = %s;",
                                params=(dt, domain))
        else:
            indices = domain.split('+')
            sql = "SELECT `code` FROM yaochengye.jq_stock_index WHERE `date` = %s AND (" + "`index_name` = '%s'" % \
                  indices[0]
            for i in indices[1:]:
                sql += " OR `index_name` = '%s'" % i
            sql += ");"
            self.cursor.execute(sql, params=(dt,))

        rows = self.cursor.fetchall()
        return [r[0] for r in rows]

    def get_ind_stk(self, dt, ind_type='zjw'):
        return pd.read_sql(
            "SELECT `ind_code`, `code` FROM yaochengye.jq_stock_industry WHERE `date` = %s AND `ind_type` = %s;",
            self.engine, index_col=['ind_code'], params=(dt, ind_type))

    def connect(self):
        self.conn = mysql.connector.connect(**self.db_cfg)
        self.cursor = self.conn.cursor()

    def close(self):
        self.cursor.close()
        self.conn.close()
