# -*- coding: utf-8 -*-
"""joinquant py2.7"""

import datetime
import json

import MySQLdb
import pandas as pd
from jqdata import *
from sqlalchemy import create_engine


class Data(object):
    def __init__(self, start, end, dry_run):
        with open("d.json", 'r') as f:
            self.DB_CFG = json.load(f)

        self.DRY_RUN = dry_run
        self.STKS = None
        self.START_END = None
        self.ENGINE = create_engine(
            "mysql+mysqldb://%(user)s:%(passwd)s@%(host)s:%(port)s/%(db)s?charset=%(charset)s" % self.DB_CFG,
            echo=False)

        self.DTS = get_trade_days(start_date=start, end_date=end)
        self.START = self.DTS[0]
        self.END = self.DTS[-1]
        self.ALL_DTS = get_trade_days(start_date=datetime.date(2005, 1, 1), end_date=end)

    def get_all_stks(self):
        df = get_all_securities(types=['stock'])
        self.STKS = sorted(df[df.start_date <= self.END].index)

    def stks_daily_to_sql(self, stks):
        """一次插入一只股票某段时间内的记录

        并行：分股票插入
        """

        fq = 'post'
        fields = ['open', 'close', 'low', 'high', 'volume', 'money', 'factor',
                  'high_limit', 'low_limit', 'avg', 'pre_close', 'paused']
        for i, stk in enumerate(stks):
            start = self.START
            end = self.END
            d = get_security_info(stk)
            if d.start_date > start:
                start = d.start_date
            if d.end_date < end:
                end = d.end_date
            df = get_daily(stk, fq, fields, start, end)
            if not self.DRY_RUN:
                df.to_sql('jq_stock_daily_post', self.ENGINE, if_exists='append', index=False)
            print(i, stk, start, end, len(df))

    def index_daily_to_sql(self, indices):
        """一次插入一个指数某段时间内的记录

        并行：分指数插入
        """

        fields = ['open', 'close', 'low', 'high', 'volume', 'money',
                  'high_limit', 'low_limit', 'avg', 'pre_close']
        for index in indices:
            start = self.START
            end = self.END
            d = get_security_info(index)
            if d.start_date > start:
                start = d.start_date
            if d.end_date < end:
                end = d.end_date
            df = get_price(index, start_date=start, end_date=end, frequency='1d', fields=fields)
            df['date'] = df.index
            df['code'] = index
            if not self.DRY_RUN:
                df.to_sql('jq_index_daily', self.ENGINE, if_exists='append', index=False)
            print(index, start, end, len(df))

    def trade_dates(self):
        d = get_all_trade_days()
        d = [str(dt) for dt in d]
        with open('trade_dates.json', 'w') as f:
            json.dump(d, f)

    def trade_dates_to_sql(self):
        conn = MySQLdb.connect(**self.DB_CFG)
        cr = conn.cursor()
        cr.execute("""DROP TABLE IF EXISTS `jq_trade_date`;
CREATE TABLE `jq_trade_date` (
    `date` DATE NOT NULL,
    PRIMARY KEY (`date`)
)  ENGINE=INNODB DEFAULT CHARSET=UTF8MB4;""")
        cr.close()
        conn.close()

        d = sorted(get_all_trade_days())
        df = pd.DataFrame(data=d, columns=['date'])
        df.to_sql('jq_trade_date', self.ENGINE, if_exists='append', index=False)
        print("trade date %s ~ %s" % (d[0], d[-1]))

    def start_end(self, types):
        df = get_all_securities(types)
        df['code'] = df.index

        conn = MySQLdb.connect(**self.DB_CFG)
        cr = conn.cursor()
        cr.execute("""DROP TABLE IF EXISTS `jq_start_end`;
CREATE TABLE `jq_start_end` (
    `ctime` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `rtime` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    `code` CHAR(11) NOT NULL,
    `display_name` VARCHAR(20) NOT NULL,
    `name` VARCHAR(10) NOT NULL,
    `start_date` DATE NOT NULL,
    `end_date` DATE NOT NULL,
    `type` CHAR(5) NOT NULL,
    PRIMARY KEY (`code`)
)  ENGINE=INNODB DEFAULT CHARSET=UTF8MB4;""")
        cr.close()
        conn.close()

        if not self.DRY_RUN:
            df.to_sql('jq_start_end', self.ENGINE, if_exists='append', index=False)
        print("insert total codes: %d" % len(df))

    def get_ind_info(self, inds):
        conn = MySQLdb.connect(**self.DB_CFG)
        cr = conn.cursor()
        cr.execute("""DROP TABLE IF EXISTS `jq_ind_info`;
CREATE TABLE `jq_ind_info` (
    `ctime` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `rtime` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    `ind_type` VARCHAR(10) NOT NULL,
    `ind_code` VARCHAR(10) NOT NULL,
    `ind_name` VARCHAR(40) NOT NULL,
    `start_date` DATE NOT NULL,
    PRIMARY KEY (`ind_type` , `ind_code`)
)  ENGINE=INNODB DEFAULT CHARSET=UTF8MB4;""")
        cr.close()
        conn.close()

        df = pd.DataFrame()
        for ind in inds:
            tmp = get_industries(name=ind)
            tmp['ind_type'] = ind
            tmp['ind_code'] = tmp.index
            tmp['ind_name'] = tmp.name
            tmp.drop('name', axis=1, inplace=True)
            df = df.append(tmp)
        if not self.DRY_RUN:
            df.to_sql('jq_ind_info', self.ENGINE, if_exists='append', index=False)
        print("ind_type num: %d, total: %d" % (len(inds), len(df)))

    def get_stock_index(self, indices):
        """一次插入某个日期一只指数成分股

        并行：分指数或者分日期
        """
        for index_code, index_name in indices:
            for dt in self.DTS:
                df = get_stk_index(dt, index_code)
                df.sort(['date', 'code'], inplace=True)
                if not self.DRY_RUN:
                    df.to_sql('jq_stock_index', self.ENGINE, if_exists='append', index=False)
            print('%s: %s - %s finished.' % (index_name, self.START, self.END))

    def get_valuation(self):
        """一次插入某个日期的所有股票valuation记录

        并行：分日期插入
        """

        q = query(valuation).filter(valuation.code.in_(self.STKS))
        year = None
        for dt in self.DTS:
            if year is None:
                year = dt.year
                print("%s started." % dt)
            if year != dt.year:
                print("%d finished." % year)
                year = dt.year
                print("%s started." % dt)
            tmp = get_fundamentals(q, date=dt)
            tmp['date'] = tmp['day']
            tmp.drop('day', axis=1, inplace=True)
            if not self.DRY_RUN:
                tmp.to_sql('jq_valuation', self.ENGINE, if_exists='append', index=False)
        print("%s ~ %s finished." % (self.START, self.END))

    def get_industry(self, inds, stks):
        """一次插入一只股票某个日期间的行业分类情况

        并行：分股票插入
        """
        conn = MySQLdb.connect(**self.DB_CFG)
        cr = conn.cursor()
        cr.execute('SELECT DISTINCT `code` FROM jq_stock_industry;')
        exists = [r[0] for r in cr.fetchall()]
        cr.close()
        conn.close()

        for i, stk in enumerate(stks):
            if stk in exists:
                print(i, stk, "exists.")
                continue
            df = get_stk_ind_periods(stk, self.START, self.END, self.ALL_DTS, inds)
            if df is None:
                print(i, stk, None)
                continue
            if not self.DRY_RUN:
                df.to_sql('jq_stock_industry', self.ENGINE, if_exists='append', index=False)
            print(i, stk, len(df))

    def update_industry(self, inds, stks):
        """一次插入一只股票更新的行业分类情况

        并行：分股票插入
        """
        conn = MySQLdb.connect(**self.DB_CFG)
        cr = conn.cursor()
        q1 = "SELECT to_date, ind_code FROM jq_stock_industry WHERE code = %s AND ind_type = %s ORDER BY to_date DESC LIMIT 1;"
        q2 = "UPDATE jq_stock_industry SET to_date = %s WHERE code = %s AND ind_type = %s AND to_date = %s;"
        for i, stk in enumerate(stks):
            for ind in inds:
                cr.execute(q1, (stk, ind))
                row = cr.fetchone()
                if row is None:
                    df = get_stk_ind_periods(stk, self.START, self.END, self.ALL_DTS, [ind])
                    df.to_sql('jq_stock_industry', self.ENGINE, if_exists='append', index=False)
                    print(i, stk, ind, "no record in %s." % ind, len(df))
                    continue
                df = get_stk_ind_periods(stk, row[0], self.END, self.ALL_DTS, [ind])
                df.sort('from_date', ascending=True, inplace=True)
                if df.iloc[0]['ind_code'] == row[1]:
                    # update
                    cr.execute(q2, (df.iloc[0]['to_date'], stk, ind, row[0]))
                    print(i, stk, ind, "update: %s -> %s" % (row[0], df.iloc[0]['to_date']))
                    conn.commit()
                    # drop
                    df.drop(df.index[0], axis=0, inplace=True)
                df.to_sql('jq_stock_industry', self.ENGINE, if_exists='append', index=False)
                print(i, stk, ind, len(df))
            print(i, stk, "finished.")
        cr.close()
        conn.close()


def get_daily(stk, fq, fields, start, end):
    df = get_price(stk, start_date=start, end_date=end, frequency='1d', skip_paused=False, fields=fields, fq=fq)
    df['is_st'] = get_extras('is_st', stk, start_date=start, end_date=end)[stk]
    df['is_paused'] = df['paused']
    df['date'] = df.index
    df['code'] = stk
    df.drop('paused', axis=1, inplace=True)
    return df


def get_stk_index(dt, index_code):
    s = get_index_stocks(index_code, dt)
    df = pd.DataFrame({'code': s, 'date': dt, 'index': index_code})
    return df


def get_stk_ind(stk, dt, inds):
    r = dict()
    tmp = get_industry(stk, dt)[stk]
    for ind in inds:
        if ind not in tmp:
            r[ind] = None
        else:
            r[ind] = tmp[ind]['industry_code']
    return r


def before(dt, dts):
    i = list(dts).index(dt)
    return dts[i - 1]


def get_stk_ind_periods(stk, start, end, dts, inds):
    rslt = []

    d = get_security_info(stk)
    if d.start_date > start:
        start = d.start_date
    if d.end_date < end:
        end = d.end_date

    tmpdts = dts[(dts >= start) & (dts <= end)]
    if len(tmpdts) == 0:
        return None
    start = tmpdts[0]
    end = tmpdts[-1]

    crt_id = get_stk_ind(stk, start, inds)
    srt_dt = dict()
    for ind in inds:
        srt_dt[ind] = start

    for dt in tmpdts:
        tmp_id = get_stk_ind(stk, dt, inds)
        for ind in tmp_id:
            if tmp_id[ind] != crt_id[ind]:
                rslt.append((stk, srt_dt[ind], before(dt, dts), ind, crt_id[ind]))
                srt_dt[ind] = dt

        crt_id = tmp_id

    for ind in crt_id:
        rslt.append((stk, srt_dt[ind], end, ind, crt_id[ind]))

    return pd.DataFrame(data=rslt, columns=['code', 'from_date', 'to_date', 'ind_type', 'ind_code'])
