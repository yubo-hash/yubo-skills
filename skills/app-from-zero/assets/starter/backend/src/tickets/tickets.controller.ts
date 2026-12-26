import { Body, Controller, Get, Param, ParseIntPipe, Patch, Post, UseGuards } from '@nestjs/common';
import { CurrentUser } from '../auth/current-user.decorator';
import { JwtAuthGuard } from '../auth/jwt-auth.guard';
import { CreateTicketDto, UpdateStatusDto } from './dto/create-ticket.dto';
import { Actor, TicketsService } from './tickets.service';

@Controller('api/tickets')
@UseGuards(JwtAuthGuard)
export class TicketsController {
  constructor(private readonly tickets: TicketsService) {}

  @Get()
  list(@CurrentUser() actor: Actor) {
    return this.tickets.list(actor);
  }

  @Post()
  create(@CurrentUser() actor: Actor, @Body() body: CreateTicketDto) {
    return this.tickets.create(actor, body);
  }

  @Get(':id')
  get(@CurrentUser() actor: Actor, @Param('id', ParseIntPipe) id: number) {
    return this.tickets.get(actor, id);
  }

  @Patch(':id/status')
  updateStatus(
    @CurrentUser() actor: Actor,
    @Param('id', ParseIntPipe) id: number,
    @Body() body: UpdateStatusDto,
  ) {
    return this.tickets.updateStatus(actor, id, body);
  }
}
