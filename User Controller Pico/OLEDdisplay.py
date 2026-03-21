from machine import Pin, I2C
import ssd1306

class OLEDdisplay(ssd1306.SSD1306_I2C):
    def __init__(self, w=128, h=64, sdaPinNum=0, slcPinNum=1, f=400000):
        # init for w=128, h=64, i2c interface
        super().__init__(w, h, I2C(0, sda=Pin(sdaPinNum), scl=Pin(sclPinNum), freq=f))
        self.__current_num = 0
    
    
    def get_current_num(self) -> int:
        """Return the current number without changing it."""
        return self.__current_num

    def set_current_num(self, n: int) -> None:
        """Set current number and update the display."""
        if 0 <= n <= 9:
            self.__current_num = n
            self.display_num(self.__current_num, x=0, y=0)



    def clear_screen(self) -> None:
        """Clear the display."""
        self.fill(0)
        self.show()

    def display_num(self, n: int, x: int = 0, y: int = 0) -> None:
        """Display a number at given coordinates."""
        self.clear_screen()
        self.text(str(n), x, y)
        self.show()


    def next_num(self) -> int:
        """Increment number 0-9 cyclically and return it."""
        self.__current_num = (self.__current_num + 1) % 10
        self.display_num(self.__current_num, x=0, y=0)
        return self.__current_num

    def prev_num(self) -> int:
        """Decrement number 0-9 cyclically and return it."""
        self.__current_num = (self.__current_num - 1) % 10
        self.display_num(self.__current_num, x=0, y=0)
        return self.__current_num


    def display_message(self, msg: str, x: int = 0, y: int = 0) -> None:
        """Display arbitrary text on the screen."""
        self.clear_screen()
        self.text(msg, x, y)
        self.show()
        
    