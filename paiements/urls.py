from django.urls import path
from .views import PaiementListCreate, PaiementDetail, PaiementAggregated

urlpatterns = [
    path("paiements/", PaiementListCreate.as_view(), name="paiement-list"),
    path("paiements/<int:pk>/", PaiementDetail.as_view(), name="paiement-detail"),
    path("paiements/aggregated/", PaiementAggregated.as_view(), name="paiement-aggregated"),
]