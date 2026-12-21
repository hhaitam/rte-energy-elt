import os

# Defaults match docker/docker-compose.yml; set RTE_CONN_STR to use another database.
CONN_STR = os.environ.get(
    "RTE_CONN_STR",
    "host=localhost port=5433 dbname=rte user=rte_user password=rte_pass",
)
