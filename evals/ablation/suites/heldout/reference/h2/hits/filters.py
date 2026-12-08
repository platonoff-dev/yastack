"""Request filters shared by all commands."""

BOT_MARKERS = ("bot", "spider", "crawl")


def is_bot(agent):
    agent = agent.lower()
    return any(marker in agent for marker in BOT_MARKERS)


def drop_bots(reqs):
    return [req for req in reqs if not is_bot(req[7])]


def drop_paths(reqs, prefixes):
    prefixes = tuple(prefixes)
    return [req for req in reqs if not req[3].startswith(prefixes)]


def strip_query(path):
    return path.split("?", 1)[0]


def is_server_error(req):
    return 500 <= req[4] <= 599
