"""Trip planning request validation."""

from math import isfinite

from rest_framework import serializers


class TripPlanSerializer(serializers.Serializer):

    origin = serializers.CharField(
        max_length=250,
        trim_whitespace=True,
    )

    destination = serializers.CharField(
        max_length=250,
        trim_whitespace=True,
    )

    departure_time = serializers.DateTimeField()

    load_lb = serializers.FloatField(
        min_value=0,
    )

    interval_miles = serializers.ChoiceField(
        choices=[10, 25, 50],
        default=25,
    )

    def validate_load_lb(self, value):

        if not isfinite(value):
            raise serializers.ValidationError(
                "Load weight must be finite."
            )

        return value

    def validate(self, attrs):

        if (
            attrs["origin"].casefold()
            == attrs["destination"].casefold()
        ):
            raise serializers.ValidationError({
                "destination": (
                    "Origin and destination must differ."
                )
            })

        return attrs
