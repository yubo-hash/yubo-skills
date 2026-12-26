import { Injectable, UnauthorizedException } from '@nestjs/common';
import { JwtService } from '@nestjs/jwt';
import { PrismaService } from '../prisma/prisma.service';
import { verifyPassword } from './password.util';

export interface LoginResult {
  accessToken: string;
  user: { id: number; username: string; role: string };
}

@Injectable()
export class AuthService {
  constructor(private readonly prisma: PrismaService, private readonly jwt: JwtService) {}

  async login(username: string, password: string): Promise<LoginResult> {
    const user = await this.prisma.user.findUnique({ where: { username } });
    // 用户不存在和密码错误返回同一句话，别告诉别人哪个账号存在
    if (!user || !verifyPassword(password, user.passwordHash)) {
      throw new UnauthorizedException('账号或密码不对');
    }
    const accessToken = this.jwt.sign({ sub: user.id, username: user.username, role: user.role });
    return {
      accessToken,
      user: { id: user.id, username: user.username, role: user.role },
    };
  }
}
