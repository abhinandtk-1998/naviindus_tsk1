from django.db import models

# Create your models here.
class Airport(models.Model):
    airport_code = models.CharField(max_length=100, unique=True)


    
class Route(models.Model):
    source_airport_code = models.ForeignKey(Airport, related_name='source_airport', on_delete=models.CASCADE)
    destination_airport_code = models.CharField(max_length=100)
    position = models.CharField(max_length=100)
    duration = models.FloatField()

    


