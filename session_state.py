last_used_database_name = None


def remember_last_database_name(database_name):
    global last_used_database_name
    last_used_database_name = database_name


def read_last_database_name():
    return last_used_database_name