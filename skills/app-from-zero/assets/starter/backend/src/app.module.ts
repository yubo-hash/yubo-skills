import '../scripts/env';
import { Module } from '@nestjs/common';
import { JwtModule } from '@nestjs/jwt';
import { AuthController } from './auth/auth.controller';
import { AuthService } from './auth/auth.service';
import { JwtAuthGuard } from './auth/jwt-auth.guard';
import { HealthController } from './health.controller';
import { PrismaModule } from './prisma/prisma.module';
import { TicketsController } from './tickets/tickets.controller';
import { TicketsService } from './tickets/tickets.service';

const secret = process.env.SECRET_KEY;
if (!secret || secret.startsWith('change-me')) {
  throw new Error('请先运行 node scripts/local.mjs setup 生成本机配置，已有配置请检查 SECRET_KEY。');
}

@Module({
  imports: [
    PrismaModule,
    JwtModule.register({
      secret,
      signOptions: { expiresIn: process.env.TOKEN_EXPIRES_IN ?? '8h' },
    }),
  ],
  controllers: [HealthController, AuthController, TicketsController],
  providers: [AuthService, TicketsService, JwtAuthGuard],
})
export class AppModule {}
