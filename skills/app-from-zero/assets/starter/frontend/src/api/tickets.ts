import { client } from './client';

export interface Ticket {
  id: number;
  title: string;
  description: string;
  location: string;
  status: string;
  reporterId: number;
  createdAt: string;
}

export interface TicketInput {
  title: string;
  description?: string;
  location?: string;
}

export async function fetchTickets() {
  const { data } = await client.get<Ticket[]>('/tickets');
  return data;
}

export async function createTicket(input: TicketInput) {
  const { data } = await client.post<Ticket>('/tickets', input);
  return data;
}

export async function updateTicketStatus(id: number, status: string) {
  const { data } = await client.patch<Ticket>(`/tickets/${id}/status`, { status });
  return data;
}
