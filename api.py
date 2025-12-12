from livekit.agents.llm import function_tool
from livekit.agents import llm, RunContext
import enum
from typing import Annotated
import logging
from db_driver import DatabaseDriver

logger = logging.getLogger("user-data")
logger.setLevel(logging.INFO)

DB = DatabaseDriver()

class CarDetails(enum.Enum):
    VIN = "vin"
    Make = "make"
    Model = "model"
    Year = "year"
    

class AssistantFnc():
    def __init__(self):
        super().__init__()
        
        self._car_details = {
            CarDetails.VIN: "",
            CarDetails.Make: "",
            CarDetails.Model: "",
            CarDetails.Year: ""
        }
    
    def get_car_str(self):
        car_str = ""
        for key, value in self._car_details.items():
            car_str += f"{key}: {value}\n"
            
        return car_str
    
    @function_tool()
    async def lookup_car(self, context:RunContext, vin:str):
        """lookup a car by its vin.
        Args:
            context (RunContext): The run context.
            vin (str): The vin of the car to lookup.
        Returns:
            str: The car details or not found message.
        """
        

        logger.info("lookup car - vin: %s", vin)
        
        result = DB.get_car_by_vin(vin)
        if result is None:
            return "Car not found"
        
        self._car_details = {
            CarDetails.VIN: result.vin,
            CarDetails.Make: result.make,
            CarDetails.Model: result.model,
            CarDetails.Year: result.year
        }
        
        return f"The car details are: {self.get_car_str()}"
    
    @function_tool()
    async def get_car_details(self, context:RunContext, retrieve:bool= True):
        """ get the details of the current car.
            Args:
                context (RunContext): The run context.
                retrieve (bool): Always true to retrieve details.
                
            Returns:
                str: The current car details including VIN, make, model, and year.
    
        """
        logger.info("get car  details")
        return f"The car details are: {self.get_car_str()}"
    
    @function_tool()
    async def create_car(self, context:RunContext, vin:str, make:str, model:str, year:int):
        """create a new car.
        Args:
            context (RunContext): The run context.
            vin (str): The vin of the car.
            make (str): The make of the car.
            model (str): The model of the car.
            year (int): The year of the car.
        Returns:
            str: Success or failure message."""
        
        logger.info("create car - vin: %s, make: %s, model: %s, year: %s", vin, make, model, year)
        result = DB.create_car(vin, make, model, year)
        if result is None:
            return "Failed to create car"
        
        self._car_details = {
            CarDetails.VIN: result.vin,
            CarDetails.Make: result.make,
            CarDetails.Model: result.model,
            CarDetails.Year: result.year
        }
        
        return "car created!"
    
    def has_car(self):
        return self._car_details[CarDetails.VIN] != ""