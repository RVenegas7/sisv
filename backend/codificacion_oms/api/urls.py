from rest_framework.routers import SimpleRouter

from .views import (
    LoteViewSet,
    NoResueltoViewSet,
    ResultadoViewSet,
    ResumenViewSet,
)

router = SimpleRouter()
router.register("resumen", ResumenViewSet, basename="codificacion-oms-resumen")
router.register("lotes", LoteViewSet, basename="codificacion-oms-lotes")
router.register("resultados", ResultadoViewSet, basename="codificacion-oms-resultados")
router.register(
    "no-resueltos", NoResueltoViewSet, basename="codificacion-oms-no-resueltos"
)

urlpatterns = router.urls
