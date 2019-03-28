# -*- coding: utf-8 -*-

import datetime
import json

import matplotlib.pyplot as plt
import pandas as pd
import prettytable
from six import string_types


def date_to_datetime(dt):
    return datetime.datetime(dt.year, dt.month, dt.day)


with open("basic-data/trade_dates.json", "r") as f:
    TRD_DAYS = json.load(f)

TRD_DAYS = [datetime.datetime.strptime(dt, '%Y-%m-%d') for dt in TRD_DAYS]
TODAY = date_to_datetime(datetime.date.today())


def check_trans_date(date):
    if isinstance(date, datetime.datetime):
        return date
    if isinstance(date, datetime.date):
        return date_to_datetime(date)
    if isinstance(date, string_types):
        return datetime.datetime.strptime(date, '%Y-%m-%d')
    return None


def get_trd_day_behind(dt):
    dt = check_trans_date(dt)
    if dt is None:
        return None

    for d in TRD_DAYS:
        if d < dt:
            continue
        if d > dt:
            return d


def get_trd_day_or_behind(dt):
    dt = check_trans_date(dt)
    if dt is None:
        return None

    for d in TRD_DAYS:
        if d < dt:
            continue
        if d >= dt:
            return d


def get_trd_day_before(dt):
    dt = check_trans_date(dt)
    if dt is None:
        return None

    for i, d in enumerate(TRD_DAYS):
        if d < dt:
            continue
        if d >= dt:
            return TRD_DAYS[i - 1]


def get_trd_day_or_before(dt):
    dt = check_trans_date(dt)
    if dt is None:
        return None

    for i, d in enumerate(TRD_DAYS):
        if d < dt:
            continue
        if d > dt:
            return TRD_DAYS[i - 1]


def get_relative_day(dt, offset, cut_to_today=False):
    dt = check_trans_date(dt)

    if dt not in TRD_DAYS:
        return None
    i = TRD_DAYS.index(dt)
    if i + offset >= len(TRD_DAYS):
        odt = TRD_DAYS[-1]
    else:
        odt = TRD_DAYS[i + offset]

    if cut_to_today and odt >= TODAY:
        return TODAY
    return odt


def is_trade_day(dt):
    dt = check_trans_date(dt)
    return dt in TRD_DAYS


def get_period_between(dt1, dt2, interval=1):
    dt1 = check_trans_date(dt1)
    dt2 = check_trans_date(dt2)
    i1 = TRD_DAYS.index(dt1)
    i2 = TRD_DAYS.index(dt2)
    return TRD_DAYS[i1:i2 + 1:interval]


def add_xsh(code):
    if not isinstance(code, string_types):
        raise ValueError("Invalid Stock Code")

    if len(code) != 6:
        raise ValueError("Invalid Stock Code")

    if code[0] == '6':
        return '%s.XSHG' % code
    return '%s.XSHE' % code


def remove_xsh(code):
    if not isinstance(code, string_types):
        raise ValueError("Invalid Stock Code")

    if len(code) != 11:
        raise ValueError("Invalid Stock Code")
    return code[-5:]


def bar_annotate(ax, float_format):
    for rect in ax.patches:
        # Get X and Y placement of label from rect.
        y_value = rect.get_height()
        x_value = rect.get_x() + rect.get_width() / 2

        # Number of points between bar and label. Change to your liking.
        space = 1
        # Vertical alignment for positive values
        va = 'bottom'

        # If value of bar is negative: Place label below bar
        if y_value < 0:
            # Invert space to place label below
            space *= -1
            # Vertically align label at top
            va = 'top'

        # Use Y value as label and format number with one decimal place
        label = float_format % y_value

        # Create annotation
        ax.annotate(label, (x_value, y_value), xytext=(0, space), textcoords="offset points", ha='center', va=va)


def barh_annotate(ax, float_format):
    for rect in ax.patches:
        # Get X and Y placement of label from rect.
        x_value = rect.get_width()
        y_value = rect.get_y() + rect.get_height() / 2

        # Number of points between bar and label. Change to your liking.
        space = 1
        # Vertical alignment for positive values
        ha = 'left'

        # If value of bar is negative: Place label left of bar
        if x_value < 0:
            # Invert space to place label to the left
            space *= -1
            # Horizontally align label at right
            ha = 'right'

        # Use X value as label and format number with one decimal place
        label = float_format % x_value

        # Create annotation
        ax.annotate(label, (x_value, y_value), xytext=(space, 0), textcoords="offset points", va='center', ha=ha)


def smaller_date_period(*periods):
    """
    在输入的所有时间间隔中，找到都重合的时间间隔

    :param periods: list of tuples [(dt1, dt2), (dt3, dt4), ...]
    :return: a tuple, (dt1, dt2)
    """

    for s, e in periods:
        if s > e:
            raise ValueError('start date > end date')

    starts = sorted([p[0] for p in periods])
    ends = sorted([p[-1] for p in periods])

    for s in starts:
        if s > ends[0]:
            return None, None
    for e in ends:
        if e < starts[-1]:
            return None, None

    return starts[-1], ends[0]


def calc_risk_indicator(rtn, brtn):
    FreeRtn = 0.04
    ToRtn = rtn.prod() - 1
    AnRtn = (ToRtn + 1) ** (250. / rtn.size) - 1
    AlgoVol = rtn.std() * (250 ** 0.5)
    Sharpe = (AnRtn - FreeRtn) / AlgoVol
    Beta = rtn.cov(brtn) / brtn.var()
    ToRtn_b = brtn.prod() - 1
    AnRtn_b = (ToRtn_b + 1) ** (250. / brtn.size) - 1
    Alpha = AnRtn - (FreeRtn + Beta * (AnRtn_b - FreeRtn))
    # InfoRatio = (AnRtn - AnRtn_b) / ((rtn - brtn).std() * (250 ** 0.5))
    DownRisk = calc_downside_risk(rtn)
    Sortino = (AnRtn - FreeRtn) / DownRisk
    MaxDrawdown, from_, to_ = calc_max_drawdown(rtn)

    return ToRtn, AnRtn, Sharpe, Alpha, Beta, Sortino, MaxDrawdown, from_, to_


def calc_downside_risk(rtn):
    sum = 0
    for i, v in enumerate(rtn):
        r = rtn[:i + 1].mean()
        sum += (v - r) ** 2 if v < r else 0
    return (sum * 250 / rtn.size) ** 0.5


def calc_max_drawdown(rtn):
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


def calc_turnover(pstn1, pstn2):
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

    return trdval / totval / 2


def sorted_map_score(dt_factor, deciles):
    tmp = pd.Series(index=dt_factor.index)
    for i, i1, i2 in gen_indices(dt_factor.size, deciles):
        tmp[dt_factor[i1:i2].index] = i
    return tmp


def plot_net_value(rtn, brtn, benchmark, logy):
    st_dt = rtn.index[0]
    ed_dt = get_trd_day_behind(rtn.index[-1])
    value = pd.DataFrame(index=get_period_between(st_dt, ed_dt))

    # 单位净值曲线: 第一分位, 基准, 超额
    value['Strategy'] = rtn.cumprod()
    value[benchmark] = brtn.cumprod()
    value['Exceed Rtn'] = value['Strategy'] / value[benchmark]
    value = value.shift(1)
    value.iloc[0] = 1

    # 单位净值曲线图
    fig, axes = plt.subplots()
    value.plot(grid=True, figsize=[30, 10], ax=axes, logy=logy, fontsize=15,
               title='Net Value %s ~ %s logy(%s)' % (st_dt.date(), ed_dt.date(), logy),
               xticks=[datetime.date(y, 1, 1) for y in
                       range(value.index[0].date().year, value.index[-1].date().year + 2)])
    plt.show()


def gen_indices(n, d):
    s = n / float(d)
    for i in range(1, d + 1):
        yield i, int(s * (i - 1) + 0.5), int(s * i + 0.5)


def show_corr(interval, df, figsize=(16, 5)):
    corr_name = df.columns[0]
    corr = df[corr_name]
    pv = df['pValue']
    df['%s-MA20' % corr_name] = df[corr_name].rolling(20).mean()

    fig, ax = plt.subplots()
    df.plot(kind='line', y=[corr_name, '%s-MA20' % corr_name], ax=ax, grid=True, figsize=figsize)
    plt.show()

    pt = prettytable.PrettyTable(['Field1', 'Value1', 'Field2', 'Value2'], hrules=prettytable.ALL)
    pt.add_row(['%s Mean' % corr_name, corr.mean(), 'P-Value Mean', pv.mean()])
    pt.add_row(['%s Abs Mean' % corr_name, corr.abs().mean(),
                'P-Value < 0.05', 1. * pv[pv < 0.05].count() / pv.count()])
    pt.add_row(['%s Std' % corr_name, corr.std(), 'P-Value > 0.05', 1. * pv[pv > 0.05].count() / pv.count()])
    pt.add_row(['%s > 0' % corr_name, 1. * corr[corr > 0].count() / corr.count(),
                '%s Mean / %s Std' % (corr_name, corr_name), corr.mean() / corr.std()])
    pt.add_row(['%s < 0' % corr_name, 1. * corr[corr < 0].count() / corr.count(), '', ''])
    pt.align['Field1'] = 'l'
    pt.align['Value1'] = 'r'
    pt.align['Field2'] = 'l'
    pt.align['Value2'] = 'r'
    pt.float_format = '.3'

    print('%s calc interval %d from %s ~ %s, total %d periods.' % (
        corr_name, interval, df.index[0].date(), df.index[-1].date(), len(df)))
    print(pt)
