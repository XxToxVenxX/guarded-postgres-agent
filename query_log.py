executed_queries = []


def record_executed_query(validated_query):
    executed_queries.append(validated_query)


def read_executed_queries():
    return list(executed_queries)


def clear_executed_queries():
    executed_queries.clear()
