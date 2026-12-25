from logging_setup import get_logger

executed_queries = []
query_logger = get_logger("query_log")


def record_executed_query(validated_query):
    executed_queries.append(validated_query)
    query_logger.info("query executed: %r", validated_query)


def read_executed_queries():
    return list(executed_queries)


def clear_executed_queries():
    executed_queries.clear()
