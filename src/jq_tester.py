# coding: utf-8
"""单因子分位测试及调参框架

Created: 2018-06-07 15:37
LastMod: 2018-11-08 10:10
Author: Yaocheng Ye
"""

import datetime

import pandas as pd
from six import StringIO


def initialize(context):
    set_params()
    set_variables()
    set_backtest()

    run_daily(trade, time='15:00', reference_security='000001.XSHG')


def process_initialize(context):
    if g.factor_path is None:
        raise ValueError('Factor csv path is not specified!')
    g.factor = pd.read_csv(StringIO(read_file(g.factor_path)), index_col=0, parse_dates=True)
    print('Read factor csv at: %s' % g.factor_path)

    if g.i_quantile > g.quantiles:
        raise ValueError('%dth quantile in %d quantiles!' % (g.i_quantile, g.quantiles))


def set_params():
    """策略参数"""

    g.tc = 1  # 调仓频率
    g.factor_path = 'factor-tester/factor/pe_ratio.csv'  # 因子文件路径
    g.i_quantile = 1  # 第几分位
    g.quantiles = 10  # 总共多少分位
    g.weight_type = 'equal'  # 个股权重，equal-等权，factor-按因子值加权，mkt_cap-市值加权
    g.large_cap_cut = 1000  # None or integer
    g.zscore = False  # 是否采用z-score标准化因子
    g.index_pool = 'None'  # 指数样本股，None-全体A股\hs300\zz500\hs300+zz500


def set_variables():
    """中间变量"""

    g.tdays = -1
    g.if_trade = True
    g.stks_pool = []


def set_backtest():
    """回测条件"""

    set_benchmark('000001.XSHG')
    set_option('use_real_price', True)
    set_option('order_volume_ratio', 0.1)
    log.set_level('order', 'error')


def before_trading_start(context):
    # 根据调仓频率决定当日是否交易
    g.tdays += 1
    if g.tdays % g.tc != 0:
        g.if_trade = False
        return
    g.if_trade = True

    dt = context.current_dt.date()
    set_slip_fee(dt)
    set_stks_pool(dt)


def set_slip_fee(dt):
    set_slippage(PriceRelatedSlippage(0.00246))

    if dt > datetime.date(2013, 1, 1):
        set_order_cost(
            OrderCost(
                open_tax=0,
                close_tax=0.001,
                open_commission=0.0003,
                close_commission=0.0003,
                close_today_commission=0,
                min_commission=5),
            type='stock')
    elif dt > datetime.date(2011, 1, 1):
        set_order_cost(
            OrderCost(
                open_tax=0,
                close_tax=0.001,
                open_commission=0.001,
                close_commission=0.001,
                close_today_commission=0,
                min_commission=5),
            type='stock')
    elif dt > datetime.date(2009, 1, 1):
        set_order_cost(
            OrderCost(
                open_tax=0,
                close_tax=0.001,
                open_commission=0.002,
                close_commission=0.002,
                close_today_commission=0,
                min_commission=5),
            type='stock')
    else:
        set_order_cost(
            OrderCost(
                open_tax=0,
                close_tax=0.001,
                open_commission=0.003,
                close_commission=0.003,
                close_today_commission=0,
                min_commission=5),
            type='stock')


def set_stks_pool(dt):
    if g.index_pool == 'hs300':
        stks = get_index_stocks('000300.XSHG')
    elif g.index_pool == 'zz500':
        stks = get_index_stocks('000905.XSHG')
    elif g.index_pool == 'hs300+zz500':
        stks = get_index_stocks('000300.XSHG') + get_index_stocks('000905.XSHG')
    else:
        stks = list(get_all_securities(types=['stock'], date=dt).index)

    # 剔除60天内新股
    sdt = dt - datetime.timedelta(days=60)
    stks = [s for s in stks if get_security_info(s).start_date < sdt]

    # 剔除当日停牌股
    current = get_current_data()
    stks = [s for s in stks if not current[s].paused]

    # 剔除ST股
    stks = [s for s in stks if not current[s].is_st]

    g.stks_pool = stks


def trade(context):
    if not g.if_trade:
        return

    dt = context.current_dt.date()
    today_factor = g.factor.loc[dt, g.stks_pool].dropna()
    if g.zscore:
        today_factor = zscore(today_factor)

    today_factor.sort(ascending=True, inplace=True)
    print('Describe:\n%s' % today_factor.describe())

    quantile_n = len(today_factor) / g.quantiles
    today_factor = today_factor[quantile_n * (g.i_quantile - 1):quantile_n * g.i_quantile]
    print('Today Factor:\n%s' % today_factor.describe())

    totval = context.portfolio.total_value
    trdval = 0.

    sell(context, today_factor)
    hold_stks = hold_pstn(totval, today_factor)
    buy_or_adjust(hold_stks)

    # 记录
    record(pstn_num=len(context.portfolio.positions.keys()))
    for v in get_trades().values():
        trdval += v.amount * v.price
    record(turnover=trdval / totval)


def hold_pstn(tval, today_factor):
    """计算相应的仓位"""

    if g.weight_type == 'equal':
        return pd.Series(tval / len(today_factor), index=today_factor.index)
    elif g.weight_type == 'factor':
        return today_factor.abs() / today_factor.abs().sum() * tval
    elif g.weight_type == 'mkt_cap':
        return weight_mkt_cap(list(today_factor.index), tval)
    else:
        raise ValueError('Unsupported weight type!')


def sell(context, today_factor):
    for stk in list(context.portfolio.positions.keys()):
        if stk not in today_factor.index:
            order_target_value(stk, 0)


def buy_or_adjust(hold_stks):
    for stk in hold_stks.index:
        order_target_value(stk, hold_stks[stk])


def zscore(s):
    if not isinstance(s, pd.Series):
        raise ValueError('z-score need pd.Series as parameter')
    return (s - s.mean()) / s.std()


def weight_mkt_cap(stks, total):
    q = query(valuation.code, valuation.market_cap).filter(valuation.code.in_(stks))
    s = get_fundamentals(q).set_index('code').market_cap
    if isinstance(g.large_cap_cut, int):
        s[s > g.large_cap_cut] = g.large_cap_cut
    return s / s.sum() * total
