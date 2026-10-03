package ma.hbpremium.pointage.di

import dagger.Binds
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import kotlinx.serialization.json.Json
import ma.hbpremium.pointage.BuildConfig
import ma.hbpremium.pointage.data.api.PointageApi
import ma.hbpremium.pointage.data.auth.AuthRepository
import ma.hbpremium.pointage.data.auth.BearerInterceptor
import ma.hbpremium.pointage.data.auth.DefaultAuthRepository
import ma.hbpremium.pointage.data.auth.EncryptedTokenStore
import ma.hbpremium.pointage.data.auth.TokenAuthenticator
import ma.hbpremium.pointage.data.auth.TokenStore
import ma.hbpremium.pointage.data.punch.AndroidDeviceClock
import ma.hbpremium.pointage.data.punch.DefaultPunchRepository
import ma.hbpremium.pointage.data.punch.DeviceClock
import ma.hbpremium.pointage.data.punch.PunchRepository
import ma.hbpremium.pointage.location.FusedLocationService
import ma.hbpremium.pointage.location.LocationService
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import java.util.concurrent.TimeUnit
import javax.inject.Named
import javax.inject.Singleton

@Module
@InstallIn(SingletonComponent::class)
object NetworkModule {
    @Provides
    @Singleton
    fun json(): Json =
        Json {
            ignoreUnknownKeys = true
            explicitNulls = false
        }

    private fun baseClient(): OkHttpClient.Builder =
        OkHttpClient
            .Builder()
            .connectTimeout(10, TimeUnit.SECONDS)
            .readTimeout(15, TimeUnit.SECONDS)
            .apply {
                if (BuildConfig.DEBUG) {
                    // Headers are never logged: they carry tokens (SDD §10.4).
                    addInterceptor(HttpLoggingInterceptor().setLevel(HttpLoggingInterceptor.Level.BASIC))
                }
            }

    private fun retrofit(
        client: OkHttpClient,
        json: Json,
    ): PointageApi =
        Retrofit
            .Builder()
            .baseUrl(BuildConfig.API_BASE_URL)
            .client(client)
            .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
            .build()
            .create(PointageApi::class.java)

    /** Authenticated API: bearer token + refresh-on-401. */
    @Provides
    @Singleton
    fun api(
        json: Json,
        bearer: BearerInterceptor,
        authenticator: TokenAuthenticator,
    ): PointageApi = retrofit(baseClient().addInterceptor(bearer).authenticator(authenticator).build(), json)

    /** Unauthenticated API for login/refresh/logout. */
    @Provides
    @Singleton
    @Named("auth")
    fun authApi(json: Json): PointageApi = retrofit(baseClient().build(), json)
}

@Module
@InstallIn(SingletonComponent::class)
abstract class BindingsModule {
    @Binds
    abstract fun tokenStore(impl: EncryptedTokenStore): TokenStore

    @Binds
    abstract fun authRepository(impl: DefaultAuthRepository): AuthRepository

    @Binds
    abstract fun punchRepository(impl: DefaultPunchRepository): PunchRepository

    @Binds
    abstract fun locationService(impl: FusedLocationService): LocationService

    @Binds
    abstract fun deviceClock(impl: AndroidDeviceClock): DeviceClock
}
