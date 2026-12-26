import { ForbiddenException, Injectable, NotFoundException } from '@nestjs/common';
import { PrismaService } from '../prisma/prisma.service';
import { CreateTicketDto, UpdateStatusDto } from './dto/create-ticket.dto';

export interface Actor {
  id: number;
  username: string;
  role: string;
}

@Injectable()
export class TicketsService {
  constructor(private readonly prisma: PrismaService) {}

  async list(actor: Actor) {
    // 管理员看全部，普通用户只看自己建的。这段判断很重要，别删。
    return this.prisma.ticket.findMany({
      where: actor.role === 'admin' ? {} : { reporterId: actor.id },
      orderBy: { createdAt: 'desc' },
      include: { reporter: { select: { id: true, username: true } } },
    });
  }

  async create(actor: Actor, body: CreateTicketDto) {
    return this.prisma.ticket.create({
      data: {
        title: body.title,
        description: body.description ?? '',
        location: body.location ?? '',
        reporterId: actor.id,
      },
    });
  }

  async get(actor: Actor, id: number) {
    const ticket = await this.prisma.ticket.findUnique({ where: { id } });
    if (!ticket) throw new NotFoundException('这条记录不存在');
    // 越权防线：不是自己的单子也看不到
    if (ticket.reporterId !== actor.id && actor.role !== 'admin') {
      throw new ForbiddenException('没有权限看这条记录');
    }
    return ticket;
  }

  async updateStatus(actor: Actor, id: number, body: UpdateStatusDto) {
    await this.get(actor, id);
    return this.prisma.ticket.update({ where: { id }, data: { status: body.status } });
  }
}
