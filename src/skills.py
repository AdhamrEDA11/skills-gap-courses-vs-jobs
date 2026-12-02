"""dim_skill dictionary: (name, family, [regex aliases]). Matching: case-insensitive word-boundary unless flagged CS."""
S=[
("SQL","database",[r"sql",r"t-sql",r"postgres(ql)?",r"mysql",r"sql server"]),
("Python","language",[r"python",r"pandas",r"numpy"]),
("R","language",[r"CS:\bR\b(?= programming| language|,| and |/| or )",r"rstudio",r"tidyverse",r"ggplot2?"]),
("Java","language",[r"java(?!script)"]),("JavaScript","language",[r"javascript",r"typescript",r"node\.?js"]),
("Scala","language",[r"scala"]),("Julia","language",[r"julia language"]),
("Excel","tool",[r"excel",r"spreadsheets?",r"google sheets"]),
("Power BI","bi_tool",[r"power ?bi",r"dax"]),("Tableau","bi_tool",[r"tableau"]),("Looker","bi_tool",[r"looker"]),
("Qlik","bi_tool",[r"qlik"]),("Data Visualization","analysis",[r"data visuali[sz]ation",r"dashboards?",r"matplotlib",r"seaborn",r"plotly"]),
("Statistics","analysis",[r"statistic(s|al)",r"hypothesis test(ing)?",r"regression",r"probability",r"a/b test(ing|s)?"]),
("Machine Learning","ml",[r"machine learning",r"scikit-learn",r"sklearn",r"xgboost",r"supervised learning"]),
("Deep Learning","ml",[r"deep learning",r"neural networks?",r"tensorflow",r"pytorch",r"keras"]),
("NLP","ml",[r"nlp",r"natural language processing",r"large language models?",r"llms?"]),
("Generative AI","ml",[r"generative ai",r"genai",r"prompt engineering"]),
("Computer Vision","ml",[r"computer vision",r"image recognition"]),
("MLOps","ml",[r"mlops",r"model deployment",r"mlflow",r"kubeflow"]),
("Forecasting","analysis",[r"forecasting",r"time series"]),
("Data Modeling","engineering",[r"data model(l)?ing",r"dimensional model(l)?ing",r"star schema"]),
("ETL / ELT","engineering",[r"etl",r"elt",r"data pipelines?",r"data integration"]),
("Data Warehousing","engineering",[r"data warehous(e|ing)",r"redshift",r"synapse"]),
("Snowflake","cloud_data",[r"snowflake"]),("BigQuery","cloud_data",[r"bigquery"]),("Databricks","cloud_data",[r"databricks"]),
("Spark","big_data",[r"(apache )?spark",r"pyspark"]),("Hadoop","big_data",[r"hadoop",r"hive"]),
("Kafka","big_data",[r"kafka",r"kinesis",r"event streaming"]),("Airflow","orchestration",[r"airflow",r"dagster",r"prefect"]),
("dbt","engineering",[r"dbt"]),("Docker","devops",[r"docker"]),("Kubernetes","devops",[r"kubernetes",r"k8s"]),
("Git","devops",[r"git(hub|lab)?"]),("CI/CD","devops",[r"ci/cd",r"continuous integration"]),("Linux / Shell","devops",[r"linux",r"bash",r"shell scripting"]),
("AWS","cloud",[r"aws",r"amazon web services",r"s3",r"ec2"]),("Azure","cloud",[r"azure"]),("GCP","cloud",[r"gcp",r"google cloud"]),
("NoSQL","database",[r"nosql",r"mongodb",r"cassandra",r"dynamodb",r"redis"]),("Data Governance","governance",[r"data governance",r"data quality",r"data catalog",r"master data"]),
("Data Cleaning","analysis",[r"data (cleaning|cleansing|wrangling|preparation)",r"data munging"]),
("Web Scraping","engineering",[r"web scraping",r"beautiful ?soup",r"scrapy"]),("APIs","engineering",[r"rest(ful)? apis?",r"\bapis?\b"]),
("Business Analysis","business",[r"business analysis",r"requirements gathering",r"stakeholders?"]),("Product Analytics","business",[r"product analytics",r"funnel analysis",r"cohort analysis"]),
("Communication","soft",[r"communication skills?",r"storytelling",r"presentation skills"]),
("SAS / SPSS","tool",[r"sas",r"spss",r"stata",r"matlab"]),("Jupyter","tool",[r"jupyter"]),
("Looker Studio","bi_tool",[r"looker studio",r"data studio"]),("SQL Window Functions","database",[r"window functions?"]),
("Graph / Network analysis","analysis",[r"graph (database|analytics)",r"neo4j",r"network analysis"]),
("Cybersecurity","other",[r"cyber ?security",r"information security"]),
("Algorithms","cs",[r"algorithms?",r"data structures"]),("Optimization","analysis",[r"optimi[sz]ation",r"linear programming"]),
("Big Data","big_data",[r"big data"]),("Data Science","analysis",[r"data science"]),("Data Analysis","analysis",[r"data analy(sis|tics)"]),
("Artificial Intelligence","ml",[r"artificial intelligence"]),("Cloud Computing","cloud",[r"cloud computing"]),
("Reporting","business",[r"reporting",r"kpis?"]),("Agile","business",[r"agile",r"scrum"]),
("Terraform / IaC","devops",[r"terraform",r"infrastructure as code"]),("Microsoft Fabric","cloud_data",[r"microsoft fabric"]),
("Power Query","bi_tool",[r"power query"]),("SSIS / SSRS","bi_tool",[r"ssis",r"ssrs",r"ssas"]),
("Alteryx","tool",[r"alteryx"]),
]
import re
def compile_all():
    out=[]
    for name,fam,al in S:
        pats=[]
        for a in al:
            cs=a.startswith("CS:");a=a[3:] if cs else a
            pats.append(re.compile(a if cs else r"(?<![\w])(?:"+a+r")(?![\w])",0 if cs else re.I))
        out.append((name,fam,pats))
    return out
