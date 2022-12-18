
class ListeningService(object):

    def __init__(self):
        self._listeners = []

    def add_message_listener(self, matcher, listener_callback):
        self._listeners.append((matcher, listener_callback))



