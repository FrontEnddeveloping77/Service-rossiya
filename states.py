from aiogram.fsm.state import State, StatesGroup


class AddWorker(StatesGroup):
    full_name = State()
    specialty = State()
    phone = State()


class AddService(StatesGroup):
    name_uz = State()
    name_ru = State()
    price = State()
    currency = State()


class EditWorker(StatesGroup):
    full_name = State()
    specialty = State()
    phone = State()


class EditService(StatesGroup):
    name_uz = State()
    name_ru = State()
    price = State()
    currency = State()


class AddCustomer(StatesGroup):
    car_plate = State()
    services = State()


class WorkerAddCar(StatesGroup):
    car_plate = State()
    services = State()
    custom_price = State()


class WorkerAttendance(StatesGroup):
    arrived_video = State()
    left_video = State()


class AdminAddCustomer(StatesGroup):
    car_plate = State()
    services = State()
    custom_price = State()


class EditOrder(StatesGroup):
    car_plate = State()
    item_price = State()
    add_services = State()
    add_custom_price = State()


class WorkerEditOrder(StatesGroup):
    car_plate = State()
    item_price = State()
    add_services = State()
    add_custom_price = State()


class PublicCustomer(StatesGroup):
    services = State()
