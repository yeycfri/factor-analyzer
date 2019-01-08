# coding: utf-8

import datetime
import json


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
    if isinstance(date, basestring):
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
    if not isinstance(code, basestring):
        raise ValueError("Invalid Stock Code")

    if len(code) != 6:
        raise ValueError("Invalid Stock Code")

    if code[0] == '6':
        return '%s.XSHG' % code
    return '%s.XSHE' % code


def remove_xsh(code):
    if not isinstance(code, basestring):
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
