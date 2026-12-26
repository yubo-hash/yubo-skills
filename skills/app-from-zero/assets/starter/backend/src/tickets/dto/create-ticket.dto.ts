import { IsInt, IsOptional, IsString, MaxLength, MinLength } from 'class-validator';

export class CreateTicketDto {
  @IsString()
  @MinLength(2, { message: '标题至少 2 个字' })
  @MaxLength(100, { message: '标题最多 100 个字' })
  title!: string;

  @IsOptional()
  @IsString()
  @MaxLength(2000, { message: '描述最多 2000 个字' })
  description?: string;

  @IsOptional()
  @IsString()
  @MaxLength(200, { message: '位置最多 200 个字' })
  location?: string;
}

export class UpdateStatusDto {
  @IsString()
  status!: string;
}
