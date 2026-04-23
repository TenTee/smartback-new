from rest_framework import serializers
from .models import Module

class ModuleSerializer(serializers.ModelSerializer):
    formateurs = serializers.SerializerMethodField()
    formations = serializers.SerializerMethodField()  # ✅ ajout

    class Meta:
        model = Module
        fields = [
            'id', 'nom', 'duree', 'coefficient',
            'has_tp', 'pourcentage_cc', 'pourcentage_sn', 'pourcentage_tp',
            'formateurs', 'formations'
        ]

    def get_formateurs(self, obj):
        return [
            {
                "id": f.id,
                "nom": f.nom,
                "email": f.email,
                "contact": f.contact
            }
            for f in obj.formateurs.all()
        ]

    def get_formations(self, obj):
        return [
            {
                "id": formation.id,
                "intitule": formation.intitule
            }
            for formation in obj.formations.all()
        ]

    def validate(self, attrs):
        has_tp = attrs.get("has_tp", False)
        p_cc = attrs.get("pourcentage_cc", 0) or 0
        p_sn = attrs.get("pourcentage_sn", 0) or 0
        p_tp = attrs.get("pourcentage_tp", 0) or 0
        if has_tp:
            if p_cc + p_sn + p_tp != 100:
                raise serializers.ValidationError("La somme CC+SN+TP doit être 100%.")
        else:
            if p_cc + p_sn != 100:
                raise serializers.ValidationError("La somme CC+SN doit être 100%.")
            attrs["pourcentage_tp"] = 0
        for key, val in [("pourcentage_cc", p_cc), ("pourcentage_sn", p_sn), ("pourcentage_tp", p_tp)]:
            if val < 0 or val > 100:
                raise serializers.ValidationError(f"{key} doit être entre 0 et 100.")
        return attrs
