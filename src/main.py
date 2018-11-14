# coding: utf-8

import click

from analyzer import Analyzer
from data import LocalBasicData


@click.group()
def cli():
    pass


@cli.command()
@click.option(
    "--bdata",
    default='basic-data/',
    help="Dir of basic data.",
    show_default=True,
    type=click.Path(exists=True))
@click.option(
    "--factor",
    prompt="Factor Path",
    help="The factor to analyze.",
    type=click.File())
def analyze(bdata, factor):
    """Analyze factor and generate report."""

    analyzer = Analyzer(LocalBasicData(bdata), factor_path=factor)
    analyzer.analyze()


@cli.command()
def genconfig():
    """Generate a default config file."""
    click.echo('Generate default config.')


if __name__ == "__main__":
    cli()
