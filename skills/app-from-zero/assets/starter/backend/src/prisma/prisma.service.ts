import { Injectable, OnModuleInit } from '@nestjs/common';
import { PrismaClient } from '@prisma/client';
import { hashPassword } from '../auth/password.util';

@Injectable()
export class PrismaService extends PrismaClient implements OnModuleInit {
  async onModuleInit() {
    await this.$connect();
    if (process.env.DEMO_MODE === '1' && process.env.NODE_ENV !== 'production') {
      await this.ensureDemoUser();
    }
  }

  // 第一次启动时建一个演示账号，省得新手还要先造用户。
  // 正式上线前务必把这里删掉，或者改掉演示密码。
  private async ensureDemoUser() {
    const count = await this.user.count();
    if (count > 0) return;
    await this.user.create({
      data: {
        username: 'demo',
        passwordHash: hashPassword('demo1234'),
        role: 'admin',
      },
    });
    console.log('[后端] 已创建演示账号 demo / demo1234（仅本地用，上线前请删掉）');
  }
}
