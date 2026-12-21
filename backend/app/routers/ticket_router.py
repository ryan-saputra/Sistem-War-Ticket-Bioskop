
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.auth import get_current_user
from app.core.exceptions import TicketNotFoundError
from app.models.booking import Booking
from app.models.ticket import Ticket

from app.repositories.ticket_repository import TicketRepository
from app.services.ticket_service import TicketService
from app.schemas.ticket import TicketResponse


router = APIRouter(prefix="/tickets", tags=["Tickets"])


def get_ticket_service(db: Session = Depends(get_db)):
    ticket_repository = TicketRepository(db)
    return TicketService(ticket_repository)


@router.get("/", response_model=list[TicketResponse])
def get_tickets(
    service: TicketService = Depends(get_ticket_service),
    current_user = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role == "admin":
        return service.get_tickets()
    return (
        db.query(Ticket)
        .join(Booking, Ticket.booking_id == Booking.id)
        .filter(
            Booking.user_id == current_user.id,
            Ticket.status == "active"
        )
        .all()
    )


@router.get("/{ticket_id}", response_model=TicketResponse)
def get_ticket(
    ticket_id: int,
    service: TicketService = Depends(get_ticket_service),
    current_user = Depends(get_current_user)
):
    try:
        ticket = service.get_ticket(ticket_id)
        if current_user.role != "admin":
            if ticket.booking.user_id != current_user.id:
                raise HTTPException(status_code=403, detail="Tidak boleh mengakses tiket pengguna lain")
            if ticket.status != "active":
                raise HTTPException(status_code=404, detail="Tiket belum diterbitkan")
        return ticket
    except TicketNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error))


@router.get("/booking/{booking_id}", response_model=list[TicketResponse])
def get_tickets_by_booking(
    booking_id: int,
    service: TicketService = Depends(get_ticket_service),
    current_user = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    booking = db.query(Booking).filter(Booking.id == booking_id).first()
    if booking is None:
        raise HTTPException(status_code=404, detail="Pemesanan tidak ditemukan")
    if current_user.role != "admin" and booking.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Tidak boleh mengakses tiket pengguna lain")

    tickets = service.get_tickets_by_booking(booking_id)
    if current_user.role != "admin":
        return [ticket for ticket in tickets if ticket.status == "active"]
    return tickets
