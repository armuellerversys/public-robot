from vehicle_client import VehicleClient

vehicle_client = VehicleClient()

vehicle_client.execute("vehicle.drive", {"direction": "forward"})