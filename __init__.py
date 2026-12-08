def classFactory(iface):
    from .empty_vector_checker import VectorEmptyChecker
    return VectorEmptyChecker(iface)
