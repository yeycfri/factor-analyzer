# -*- coding: utf-8 -*-
"""py3.7"""

import datetime
import json

import mysql.connector
import numpy as np
import pandas as pd
from sqlalchemy import create_engine


class Verifier(object):
    def __init__(self, db_cfg, start, end):
        self.DB_CFG = db_cfg
        self.ENGINE = create_engine(
            "mysql+mysqlconnector://%(user)s:%(passwd)s@%(host)s:%(port)s/%(db)s?charset=%(charset)s" % db_cfg,
            echo=False)

        self.ALL_DTS = np.array(
            pd.read_sql('SELECT * FROM jq_trade_date WHERE `date` <= %s;', self.ENGINE, params=(end,))['date'])
        self.DTS = self.ALL_DTS[(start <= self.ALL_DTS) & (self.ALL_DTS <= end)]
        self.START = self.DTS[0]
        self.END = self.DTS[-1]

        self.START_END = pd.read_sql('jq_start_end', self.ENGINE, columns=['code', 'start_date', 'end_date', 'type'],
                                     index_col=['code'])
        self.START_END['start_date'] = self.START_END.apply(lambda x: x.start_date.date(), axis=1)
        self.START_END['end_date'] = self.START_END.apply(lambda x: x.end_date.date(), axis=1)
        self.STKS = sorted(
            self.START_END[(self.START_END.type == 'stock') & (self.START_END.start_date <= self.END)].index)

    def get_start_end(self, target):
        return self.START_END.at[target, 'start_date'], self.START_END.at[target, 'end_date']

    def get_stks(self, dt):
        return list(self.START_END[(self.START_END.type == 'stock') & (self.START_END.start_date <= dt) & (
                dt <= self.START_END.end_date)].index)

    def verify_daily(self):
        """检查每只标的日期是否完整"""

        conn = mysql.connector.connect(**self.DB_CFG)
        cr = conn.cursor()

        cr.execute("SELECT DISTINCT `code` FROM jq_index_daily;")
        indices = [r[0] for r in cr.fetchall()]
        print("indices: %d, self.STKS: %d" % (len(indices), len(self.STKS)))

        q = "SELECT `date` FROM jq_stock_daily_post WHERE `code` = %s ORDER BY `date`;"
        for i, stk in enumerate(self.STKS):
            cr.execute(q, (stk,))
            dts1 = [r[0] for r in cr.fetchall()]  # dts in db

            start = self.START
            end = self.END
            st, ed = self.get_start_end(stk)
            if st > start:
                start = st
            if ed < end:
                end = ed
            dts2 = self.ALL_DTS[(start <= self.ALL_DTS) & (self.ALL_DTS <= end)]  # dts should

            if dts1[0] != dts2[0]:
                print("%4d" % i, stk, "start", dts1[0], dts2[0])
            if dts1[-1] != dts2[-1]:
                print("%4d" % i, stk, "end", dts1[-1], dts2[-1])
            if len(dts1) != len(dts2):
                print("%4d" % i, stk, "len error %d %d" % (len(dts1), len(dts2)))
            if (i % 100) == 0:
                print("%4d" % i, stk, "check")
        print("check %d stks." % len(self.STKS))

        q = "SELECT `date` FROM jq_index_daily WHERE `code` = %s ORDER BY `date`;"
        for i, stk in enumerate(indices):
            cr.execute(q, (stk,))
            dts1 = [r[0] for r in cr.fetchall()]  # dts in db

            start = self.START
            end = self.END
            st, ed = self.get_start_end(stk)
            if st > start:
                start = st
            if ed < end:
                end = ed
            dts2 = self.ALL_DTS[(start <= self.ALL_DTS) & (self.ALL_DTS <= end)]  # dts should

            if dts1[0] != dts2[0]:
                print("%4d" % i, stk, "start", dts1[0], dts2[0])
            if dts1[-1] != dts2[-1]:
                print("%4d" % i, stk, "end", dts1[-1], dts2[-1])
            if len(dts1) != len(dts2):
                print("%4d" % i, stk, "len error %d %d" % (len(dts1), len(dts2)))
            if (i % 100) == 0:
                print("%4d" % i, stk, "check")
            print("%4d %s %s ~ %s check." % (i, stk, start, end))

        cr.close()
        conn.close()

    def verify_stock_index(self, indices):
        """检查每只指数日期是否完整，及每个日期成分股个数"""

        conn = mysql.connector.connect(**self.DB_CFG)
        cr = conn.cursor()

        for index in indices:
            cr.execute('SELECT DISTINCT `date` FROM jq_stock_index WHERE `index` = %s ORDER BY `date`;', (index,))

            # check dts nums
            dts1 = [r[0] for r in cr.fetchall()]
            print(index, "start at %s." % dts1[0])
            if dts1[-1] != self.END:
                print(index, "%s not to end %s." % (dts1[-1], self.END))

            st, ed = self.get_start_end(index)
            dts2 = self.ALL_DTS[(st <= self.ALL_DTS) & (self.ALL_DTS <= ed)]
            print(index, "dts1: %d, dts2: %d" % (len(dts1), len(dts2)))
            if len(dts1) != len(dts2):
                if len(dts1) > len(dts2):
                    tmp = set(dts1) - set(dts2)
                else:
                    tmp = set(dts2) - set(dts1)
                print(index, sorted(tmp))

            # check stks nums
            cr.execute("SELECT `name` FROM jq_start_end WHERE `code` = %s;", (index,))
            name = cr.fetchone()[0]
            size = int(name[2:])
            for dt in dts1:
                cr.execute('SELECT `code` FROM fa.jq_stock_index WHERE `date` = %s AND `index` = %s;', (dt, index))
                stks = [r[0] for r in cr.fetchall()]
                if (len(stks) > size) or (len(stks) < size - 2):
                    print(index, dt, size, len(stks))

            print(index, "check.")

        cr.close()
        conn.close()

    def verify_valuation(self):
        """检查每个日期股票数是否完整"""

        conn = mysql.connector.connect(**self.DB_CFG)
        cr = conn.cursor()

        cr.execute('SELECT DISTINCT `date` FROM fa.jq_valuation ORDER BY `date`;')
        dts = [r[0] for r in cr.fetchall()]
        if len(dts) != len(self.DTS):
            print("len error", len(dts), len(self.DTS))
        if dts[0] != self.DTS[0]:
            print("start error", dts[0], self.DTS[0])
        if dts[-1] != self.DTS[-1]:
            print("end error", dts[-1], self.DTS[-1])

        for i, dt in enumerate(dts):
            cr.execute('SELECT `code` FROM fa.jq_valuation WHERE `date` = %s;', (dt,))
            stks1 = [r[0] for r in cr.fetchall()]
            stks2 = self.get_stks(dt)

            if len(stks1) != len(stks2):
                if len(stks1) > len(stks2):
                    tmp = set(stks1) - set(stks2)
                else:
                    tmp = set(stks2) - set(stks1)
                print(dt, "len stks", len(stks1), len(stks2), tmp)
                continue
            if (i % 100) == 0:
                print("%4d" % i, dt, "check.")
        print("check %d dts." % len(dts))

        cr.close()
        conn.close()

    def verify_industry(self, inds):
        """检查每只股票在相应行业分类内是否连续完整"""

        conn = mysql.connector.connect(**self.DB_CFG)
        cr = conn.cursor()

        cr.execute('SELECT DISTINCT `code` FROM jq_stock_industry ORDER BY `code`;')
        exists = [r[0] for r in cr.fetchall()]
        print("total", len(exists), len(self.STKS))

        cr.close()
        conn.close()

        for i, stk in enumerate(exists):
            start = self.START
            end = self.END
            st, ed = self.get_start_end(stk)
            if st > start:
                start = st
            if ed < end:
                end = ed
            t = self.DTS[(start <= self.DTS) & (self.DTS <= end)]
            if len(t) == 0:
                continue
            start = t[0]
            end = t[-1]

            df = pd.read_sql(
                'SELECT `from_date`, `to_date`, `ind_type`, `ind_code` FROM fa.jq_stock_industry WHERE `code` = %s;',
                self.ENGINE, params=(stk,))
            for ind in inds:
                tmp = df[df.ind_type == ind].sort_values('from_date')
                # 检查头尾
                if tmp.iloc[0].from_date != start:
                    print("error", i, stk, ind, "start", tmp.iloc[0].from_date, start)
                if tmp.iloc[-1].to_date != end:
                    print("error", i, stk, ind, "end", tmp.iloc[-1].to_date, end)

                if len(tmp) == 1:
                    continue

                # 检查记录间是否连续
                for r in range(len(tmp) - 1):
                    to_date = tmp.iloc[r].to_date
                    next_from_date = tmp.iloc[r + 1].from_date
                    if self.after(to_date) != next_from_date:
                        print("error", i, stk, ind, "not series", to_date, "->", next_from_date)
            if (i % 100) == 0:
                print("%4d" % i, stk, start, end, "check.")
        print("total %d stks check." % len(exists))

    def after(self, dt):
        i = list(self.ALL_DTS).index(dt)
        return self.ALL_DTS[i + 1]


if __name__ == "__main__":
    with open("v.json", 'r') as f:
        db = json.load(f)
    v = Verifier(db, datetime.date(2005, 1, 1), datetime.date(2019, 3, 24))
    print("---------------------- daily -------------------------------------")
    v.verify_daily()

    print("---------------------- valuation ---------------------------------")
    v.verify_valuation()

    print("---------------------- stock index -------------------------------")
    v.verify_stock_index(['000016.XSHG', '000300.XSHG', '000905.XSHG'])

    print("---------------------- industry ----------------------------------")
    v.verify_industry(['zjw', 'sw_l1', 'sw_l2', 'sw_l3', 'jq_l1', 'jq_l2'])
