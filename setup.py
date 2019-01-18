from setuptools import setup, find_packages

setup(
    name='factor-analyzer',
    version='0.1',
    author='Yaocheng Ye',
    author_email='yaochengye@capirobo.com',
    description='Factor Analyzer',
    packages=find_packages(),
    include_package_data=True,
    install_requires=[
        'Click',
        'numpy',
        'pandas',
        'prettytable',
        'matplotlib',
        'seaborn',
        'scipy',
        'mysql-connector-python',
        'SQLAlchemy',
    ],
    entry_points='''
        [console_scripts]
        fa=src.main:cli
    ''',
)