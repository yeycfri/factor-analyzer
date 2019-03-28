# coding: utf-8

from abc import ABC, abstractmethod

import MySQLdb
import pandas as pd
from sqlalchemy import create_engine

import src.tool as tool


class BasicData(ABC):
    def __init__(self):
        self.bench_code = {
            'SZZS': '000001.XSHG',
            'SZCZ': '399001.XSHE',
            'ZXBZ': '399005.XSHE',
            'CYBZ': '399006.XSHE',
            'SZ50': '000016.XSHG',
            'HS300': '000300.XSHG',
            'ZZ500': '000905.XSHG'
        }
        self.start = None
        self.end = None

    def get_index_code(self, index):
        return self.bench_code[index]

    @abstractmethod
    def connect(self):
        pass

    @abstractmethod
    def close(self):
        pass

    @abstractmethod
    def get_start_end(self, target):
        """

        :param target: target's code
        :return: datetime.datetime, datetime.datetime
        """
        pass

    @abstractmethod
    def get_daily_stks(self, dt, filter_paused, filter_st, domain, filter_new=250):
        """

        :param dt: datetime.datetime
        :param filter_new: None or int
        :param filter_paused: bool
        :param filter_st: bool
        :param domain: None, or like 'SZ50+HS300'
        :return: list of stock code
        """
        pass

    @abstractmethod
    def get_stks_rtn(self, dt, stks):
        """

        :param dt: datetime.datetime
        :param stks: list of stock code
        :return: pd.Series(index=stks, data=rtn)
        """
        pass

    @abstractmethod
    def get_daily_mkt_cap(self, dt):
        """

        :param dt: datetime.datetime
        :return: pd.Series(index=stks, data=mkt_cap)
        """
        pass

    @abstractmethod
    def get_stks_rtn_between(self, dt1, dt2, stks):
        """

        :param dt1: datetime.datetime
        :param dt2: datetime.datetime
        :param stks: list of stock code
        :return: pd.DataFrame(index=dts, columns=stks, data=rtn)
        """
        pass

    @abstractmethod
    def get_bench_rtn_between(self, dt1, dt2, bench_name):
        """

        :param dt1: datetime.datetime
        :param dt2: datetime.datetime
        :param bench_name: like 'SZ50'
        :return: pd.Series(index=dts, data=rtn)
        """
        pass

    @abstractmethod
    def get_all_stk(self, dt):
        """

        :param dt: datetime.datetime
        :return: list of stocks
        """
        pass

    @abstractmethod
    def get_index_stk(self, dt, domain):
        """

        :param dt: datetime.datetime
        :param domain: like 'SZ50+HS300'
        :return: list of stock code
        """
        pass

    @abstractmethod
    def get_ind_stk(self, dt, ind_type):
        """

        :param dt: datetime.datetime
        :param ind_type: 'zjw', 'sw_l1', ...
        :return: dict {'C35': [...], ...}
        """
        pass

    @abstractmethod
    def get_ind_info(self, ind_type):
        """

        :param ind_type: 'zjw', 'sw_l1', ...
        :return: pd.Series(index=code, data=name)
        """
        pass


class SQLBasicData(BasicData):
    def __init__(self, db_cfg):
        super(SQLBasicData, self).__init__()
        self._engine = create_engine(
            "mysql+mysqldb://%(user)s:%(passwd)s@%(host)s:%(port)s/%(db)s?charset=%(charset)s" % db_cfg, echo=False)
        self._db_cfg = db_cfg
        self._cn = None
        self._cr = None

        print('Loading file basic-data/ : close_post.csv, benchmark_close.csv')
        self._close_price = pd.read_csv('basic-data/close_post.csv', index_col=0, parse_dates=True)
        self._benchmark = pd.read_csv('basic-data/benchmark_close.csv', index_col=0, parse_dates=True)
        self._start_end = pd.read_sql("jq_start_end", self._engine, index_col=['code'],
                                      columns=['code', 'start_date', 'end_date', 'type'])
        self._rtn = (self._close_price.shift(-1) / self._close_price)[:-1]
        self._bench_rtn = (self._benchmark.shift(-1) / self._benchmark)[:-1]

        self.start = self._rtn.index[0]
        self.end = self._rtn.index[-1]

        print('Basic data load finished, from %s to %s.' % (self.start.date(), self.end.date()))

    def connect(self):
        self._cn = MySQLdb.connect(**self._db_cfg)
        self._cr = self._cn.cursor()

    def close(self):
        self._cr.close()
        self._cn.close()

    def get_start_end(self, target):
        return self._start_end.at[target, "start_date"], self._start_end.at[target, "end_date"]

    def get_daily_stks(self, dt, filter_paused, filter_st, domain, filter_new=250):
        sql = "SELECT SQL_CACHE `code` FROM jq_stock_daily_post WHERE `date`=%s"
        if filter_new is not None:
            sql += " AND `code` IN (SELECT `code` FROM jq_start_end WHERE `start_date` <= '%s')" % (
                tool.get_relative_day(dt, -filter_new))
        if filter_paused:
            sql += " AND `is_paused`=FALSE"
        if filter_st:
            sql += " AND `is_st`=FALSE"
        if domain is None:
            sql += ";"
        else:
            indices = sorted(domain.split('+'))
            indices_str = ", ".join("'{}'".format(self.get_index_code(i)) for i in indices)
            sql += " AND `code` IN (SELECT DISTINCT `code` FROM jq_stock_index WHERE `date`='%s' AND `index` IN (%s));" % (
                dt, indices_str)
        self._cr.execute(sql, args=(dt,))
        return [r[0] for r in self._cr.fetchall()]

    def get_stks_rtn(self, dt, stks):
        return self._rtn.loc[dt, stks]

    def get_daily_mkt_cap(self, dt):
        sql = "SELECT SQL_CACHE `code`, `market_cap` FROM jq_valuation WHERE `date`=%s ORDER BY `market_cap`;"
        return pd.read_sql(sql, self._engine, params=(dt,), index_col=['code'])['market_cap']

    def get_stks_rtn_between(self, dt1, dt2, stks):
        return self._rtn.loc[dt1:dt2, stks]

    def get_bench_rtn_between(self, dt1, dt2, bench_name):
        return self._bench_rtn.loc[dt1:dt2, self.get_index_code(bench_name)]

    def get_all_stk(self, dt):
        return list(self._start_end[(self._start_end.type == 'stock') & (self._start_end.start_date <= dt) &
                                    (dt <= self._start_end.end_date)].index)

    def get_index_stk(self, dt, domain):
        indices = sorted(domain.split('+'))
        indices_str = ", ".join("'{}'".format(self.get_index_code(i)) for i in indices)
        sql = "SELECT DISTINCT `code` FROM jq_stock_index WHERE `date`='%s' AND `index` IN (%s);" % (dt, indices_str)
        self._cr.execute(sql)
        return [r[0] for r in self._cr.fetchall()]

    def get_ind_stk(self, dt, ind_type):
        self._cr.execute(
            "SELECT SQL_CACHE `code`, `ind_code` FROM jq_stock_industry WHERE `ind_type`=%s AND `from_date`<=%s AND `to_date`>=%s AND `ind_code` IS NOT NULL;",
            (ind_type, dt, dt))
        r = dict()
        for code, ind_code in self._cr.fetchall():
            if ind_code not in r:
                r[ind_code] = [code]
            else:
                r[ind_code].append(code)
        return r

    def get_ind_info(self, ind_type):
        return pd.read_sql('SELECT `ind_code` as `code`, `ind_name` as `name` FROM jq_ind_info WHERE `ind_type`=%s;',
                           self._engine, params=(ind_type,), index_col=['code'])

    def test_all(self):
        import random

        self.connect()
        print("db connected.")

        tmp = self._start_end[self._start_end.type == 'stock'].index[random.randint(0, 10)]
        st, ed = self.get_start_end(tmp)
        print("stock %s, %s ~ %s" % (tmp, st, ed))
        tmp = self._start_end[self._start_end.type == 'index'].index[random.randint(0, 10)]
        st, ed = self.get_start_end(tmp)
        print("index %s, %s ~ %s" % (tmp, st, ed))
        st, ed = self.get_start_end(self.get_index_code('HS300'))
        print("HS300, %s, %s ~ %s" % (self.get_index_code('HS300'), st, ed))

        dts = tool.get_period_between(self.start, self.end)
        dt = dts[random.randint(0, len(dts))]
        print(dt)
        assert len(self.get_daily_stks(dt, True, True, None)) != 0
        assert len(self.get_daily_stks(dt, True, False, None)) != 0
        assert len(self.get_daily_stks(dt, False, True, None)) != 0
        assert len(self.get_daily_stks(dt, False, False, None)) != 0

        assert len(self.get_daily_stks(dt, True, True, 'SZ50')) != 0
        assert len(self.get_daily_stks(dt, True, True, 'SZ50+HS300')) != 0
        assert len(self.get_daily_stks(dt, True, True, 'SZ50+HS300+ZZ500')) != 0

        stks = self.get_daily_stks(dt, False, False, 'SZ50+HS300+ZZ500')

        tmp = self.get_stks_rtn(dt, stks)
        assert isinstance(tmp, pd.Series)
        assert len(tmp) != 0

        tmp = self.get_daily_mkt_cap(dt)
        assert isinstance(tmp, pd.Series)
        assert len(tmp) == len(self.get_all_stk(dt))

        i1 = random.randint(0, int(len(dts) / 2))
        i2 = random.randint(i1 + 1, len(dts))
        dt1, dt2 = dts[i1], dts[i2]
        print(dt1, dt2)

        tmp = self.get_stks_rtn_between(dt1, dt2, stks)
        assert isinstance(tmp, pd.DataFrame)
        assert len(tmp.index) == (i2 - i1 + 1)
        assert len(tmp.columns) == len(stks)

        self.get_bench_rtn_between(dt1, dt2, 'HS300')
        assert isinstance(tmp, pd.DataFrame)
        assert len(tmp.index) == (i2 - i1 + 1)

        s1 = self.get_all_stk(dt)
        s2 = self.get_daily_stks(dt, False, False, None, filter_new=None)
        assert len(s1) == len(s2)

        assert len(self.get_index_stk(dt, 'SZ50')) == len(
            self.get_daily_stks(dt, False, False, 'SZ50', filter_new=None))
        assert len(self.get_index_stk(dt, 'HS300+SZ50')) == len(
            self.get_daily_stks(dt, False, False, 'HS300+SZ50', filter_new=None))

        m = self.get_ind_stk(dt, 'zjw')
        print('zjw, key len: %d' % len(m.keys()))
        m = self.get_ind_stk(dt, 'sw_l3')
        print('sw_l3, key len: %d' % len(m.keys()))

        df = self.get_ind_info('zjw')
        assert isinstance(df, pd.DataFrame)
        assert len(df) != 0
        df = self.get_ind_info('jq_l2')
        assert isinstance(df, pd.DataFrame)
        assert len(df) != 0

        self.close()
        print("db closed.")
